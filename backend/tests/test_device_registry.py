import json
import sqlite3
import tempfile
import unittest
from pydantic import ValidationError
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import device_registry as registry


class DeviceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "devices.sqlite3"

        def connect_test():
            db = sqlite3.connect(self.db_path, timeout=5)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            return db

        self.connect_test = connect_test
        self.patch_connect = patch.object(registry, "connect", side_effect=connect_test)
        self.patch_connect.start()
        registry.init_device_registry_db()
        self.owner = {"user_id": "owner-a", "email": "owner@example.test"}
        self.other_owner = {"user_id": "owner-b", "email": "other@example.test"}

    def tearDown(self):
        self.patch_connect.stop()
        self.temp.cleanup()

    def _claim(self, code):
        return registry.claim_pairing(registry.PairingClaimIn(
            pairing_code=code,
            device_label="Desktop",
            platform="windows",
            requested_capabilities=["status"],
        ))

    def test_owner_approval_is_required_before_credential_exists(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(label="My PC"), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        self.assertEqual(claimed["status"], "pending_approval")
        self.assertFalse(claimed["credential_issued"])
        with self.assertRaises(HTTPException) as error:
            registry.authenticate_device_token("vdev_" + "x" * 64)
        self.assertEqual(error.exception.status_code, 401)

        approved = registry.approve_device(
            claimed["device_id"],
            registry.DeviceApprovalIn(granted_capabilities=["status"]),
            self.owner,
        )
        self.assertEqual(approved["status"], "active")
        self.assertEqual(approved["granted_capabilities"], ["status"])
        principal = registry.authenticate_device_token(approved["device_token"])
        self.assertEqual(principal["device_id"], claimed["device_id"])
        self.assertEqual(principal["capabilities"], ["status"])

    def test_pairing_code_is_single_use(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        self._claim(pairing["pairing_code"])
        with self.assertRaises(HTTPException) as error:
            self._claim(pairing["pairing_code"])
        self.assertEqual(error.exception.status_code, 410)

    def test_concurrent_device_approvals_issue_only_one_credential(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        barrier = Barrier(2)

        def approve():
            barrier.wait()
            try:
                return registry.approve_device(
                    claimed["device_id"],
                    registry.DeviceApprovalIn(granted_capabilities=["status"]),
                    self.owner,
                )
            except HTTPException as exc:
                return exc.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: approve(), range(2)))

        successful = [item for item in results if isinstance(item, dict)]
        self.assertEqual(len(successful), 1)
        self.assertEqual(results.count(409), 1)
        with self.connect_test() as db:
            row = db.execute(
                "SELECT status, token_hash FROM versal_devices WHERE id = ?",
                (claimed["device_id"],),
            ).fetchone()
        self.assertEqual(row["status"], "active")
        self.assertEqual(row["token_hash"], registry._digest(successful[0]["device_token"]))

    def test_device_isolation_and_revocation(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        approved = registry.approve_device(
            claimed["device_id"],
            registry.DeviceApprovalIn(granted_capabilities=["status"]),
            self.owner,
        )
        self.assertEqual(registry.list_devices(self.other_owner)["items"], [])
        with self.assertRaises(HTTPException) as error:
            registry.approve_device(
                claimed["device_id"],
                registry.DeviceApprovalIn(granted_capabilities=["status"]),
                self.other_owner,
            )
        self.assertEqual(error.exception.status_code, 404)

        revoked = registry.revoke_device(claimed["device_id"], self.owner)
        self.assertTrue(revoked["credential_revoked"])
        with self.assertRaises(HTTPException) as error:
            registry.authenticate_device_token(approved["device_token"])
        self.assertEqual(error.exception.status_code, 401)

    def test_unsupported_capability_is_rejected(self):
        with self.assertRaises(ValidationError):
            registry.DeviceApprovalIn(granted_capabilities=["usb_inventory"])

    def test_device_token_expires(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        approved = registry.approve_device(
            claimed["device_id"],
            registry.DeviceApprovalIn(granted_capabilities=["status"]),
            self.owner,
        )
        self.assertGreater(approved["expires_in"], 0)
        with self.connect_test() as db:
            db.execute(
                "UPDATE versal_devices SET token_expires_at = 0 WHERE id = ?",
                (claimed["device_id"],),
            )
        with self.assertRaises(HTTPException) as error:
            registry.authenticate_device_token(approved["device_token"])
        self.assertEqual(error.exception.status_code, 401)

    def test_only_implemented_device_capability_is_accepted(self):
        with self.assertRaises(ValidationError):
            registry.PairingClaimIn(
                pairing_code="x" * 48,
                device_label="Desktop",
                platform="windows",
                requested_capabilities=["usb_inventory"],
            )

    def test_corrupt_persisted_capabilities_fail_closed_in_device_listing(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        with self.connect_test() as db:
            db.execute(
                "UPDATE versal_devices SET requested_capabilities = ?, granted_capabilities = ? WHERE id = ?",
                ("{malformed", '["status", "remote_shell", 7]', claimed["device_id"]),
            )
        listed = registry.list_devices(self.owner)["items"][0]
        self.assertEqual(listed["requested_capabilities"], [])
        self.assertEqual(listed["granted_capabilities"], ["status"])

    def test_corrupt_granted_capabilities_never_become_device_permissions(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        approved = registry.approve_device(
            claimed["device_id"],
            registry.DeviceApprovalIn(granted_capabilities=["status"]),
            self.owner,
        )
        with self.connect_test() as db:
            db.execute(
                "UPDATE versal_devices SET granted_capabilities = ? WHERE id = ?",
                ('["status", "remote_shell", null]', claimed["device_id"]),
            )
        principal = registry.authenticate_device_token(approved["device_token"])
        self.assertEqual(principal["capabilities"], ["status"])

    def test_service_token_cannot_create_account_owned_pairing(self):
        with self.assertRaises(HTTPException) as error:
            registry.create_pairing(registry.PairingCreateIn(), {"type": "service"})
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
