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
        self.owner = {"type": "user", "user_id": "owner-a"}
        self.other_owner = {"type": "user", "user_id": "owner-b"}

    def tearDown(self):
        self.patch_connect.stop()
        self.temp.cleanup()

    def _claim(self, code):
        return registry.claim_pairing(registry.PairingClaimIn(
            pairing_code=code,
            device_label="Desktop",
            platform="windows",
            requested_capabilities=["status", "usb_inventory"],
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

    def test_cannot_grant_unrequested_capability(self):
        pairing = registry.create_pairing(registry.PairingCreateIn(), self.owner)
        claimed = self._claim(pairing["pairing_code"])
        with self.assertRaises(HTTPException) as error:
            registry.approve_device(
                claimed["device_id"],
                registry.DeviceApprovalIn(granted_capabilities=["status", "usb_inventory"]),
                self.owner,
            )
        self.assertEqual(error.exception.status_code, 422)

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

    def test_service_token_cannot_create_account_owned_pairing(self):
        with self.assertRaises(HTTPException) as error:
            registry.create_pairing(registry.PairingCreateIn(), {"type": "service"})
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
