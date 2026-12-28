import sqlite3
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app.ai6_activation import (
    activation_audit,
    disable_all_ai6_adapters,
    enable_all_validated_adapters,
    activation_status,
    init_ai6_activation_db,
    require_enabled_adapters,
    set_adapter_activation,
    validated_adapter_ids,
)
from backend.app.cognitive_core import _assessment_adapter_ids, router, run_activated_ai6_adapters
from backend.app.versal_ai6 import AI6AssessmentIn, AI6CollectiveReviewIn


class AI6ActivationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.connect_patch = patch("backend.app.ai6_activation.connect", return_value=self.db)
        self.connect_patch.start()
        init_ai6_activation_db()

    def tearDown(self):
        self.connect_patch.stop()
        self.db.close()

    def test_registered_adapters_are_not_eligible_without_ci_attestation(self):
        status = activation_status({"type": "user", "user_id": "owner-a"})
        self.assertEqual(status["registered_adapter_count"], 12)
        self.assertEqual(status["validated_adapter_count"], 0)
        self.assertEqual(status["activation_eligible_count"], 0)
        self.assertEqual(status["enabled_count"], 0)
        self.assertEqual(status["runnable_enabled_count"], 0)
        self.assertEqual(status["enabled_adapter_ids"], [])
        self.assertFalse(status["automatic_chat_routing"])
        self.assertEqual(validated_adapter_ids(), [])
        self.assertEqual(len(status["adapters"]), 12)
        self.assertTrue(all(not item["validated"] for item in status["adapters"]))
        self.assertTrue(all(not item["activation_eligible"] for item in status["adapters"]))

    def test_only_commit_and_workflow_bound_ci_attestation_unlocks_registered_ids(self):
        fake_status = {
            "canonical_adapter_coverage": {
                "adapter_ids": ["deterministic_reasoning", "dependency_plan_validation"],
            },
            "canonical_rollout": {
                "stages": [
                    {},
                    {},
                    {
                        "ci_validation_status": "passed",
                        "ci_commit_sha": "a" * 40,
                        "ci_run_id": 12345,
                        "ci_workflow_run_url": "https://github.com/Versal97/nexus-as/actions/runs/12345",
                        "ci_artifact_sha256": "c" * 64,
                        "validated_adapter_ids": [
                            "deterministic_reasoning",
                            "unregistered_adapter",
                        ],
                    },
                ],
            },
        }
        with patch("backend.app.ai6_activation.ai6_status", return_value=fake_status):
            self.assertEqual(validated_adapter_ids(), ["deterministic_reasoning"])

        fake_status["canonical_rollout"]["stages"][2]["ci_commit_sha"] = "not-a-commit"
        with patch("backend.app.ai6_activation.ai6_status", return_value=fake_status):
            self.assertEqual(validated_adapter_ids(), [])

    def test_batch_enable_is_blocked_until_ci_attestation_exists(self):
        principal = {"type": "user", "user_id": "owner-batch"}
        with self.assertRaises(HTTPException) as error:
            enable_all_validated_adapters(principal, "yes")
        self.assertEqual(error.exception.status_code, 422)

        with self.assertRaises(HTTPException) as blocked:
            enable_all_validated_adapters(
                principal, "ENABLE ALL 12 AI6 ADAPTERS", "Owner-approved batch activation"
            )
        self.assertEqual(blocked.exception.status_code, 409)
        self.assertEqual(blocked.exception.detail["error"], "ai6_validation_gate_closed")
        status = activation_status(principal)
        self.assertEqual(status["enabled_count"], 0)
        self.assertEqual(status["validated_adapter_count"], 0)
        self.assertEqual(activation_audit(principal, limit=20)["count"], 0)

    def test_enable_is_blocked_but_disable_remains_available_without_attestation(self):
        principal = {"type": "user", "user_id": "owner-a"}
        adapter_id = "collective_role_decomposition"
        with self.assertRaises(HTTPException) as blocked:
            set_adapter_activation(principal, adapter_id, True, "ENABLE " + adapter_id)
        self.assertEqual(blocked.exception.status_code, 409)

        # A legacy enabled row must remain explicitly disable-able after the gate closes.
        self.db.execute(
            "INSERT INTO ai6_adapter_activation (owner_id, adapter_id, enabled) VALUES (?, ?, 1)",
            ("user:owner-a", adapter_id),
        )
        self.db.commit()
        disabled = set_adapter_activation(
            principal, adapter_id, False, "DISABLE " + adapter_id, "Emergency rollback"
        )
        self.assertFalse(disabled["enabled"])
        self.assertTrue(disabled["audit_recorded"])
        self.assertEqual(activation_status(principal)["enabled_count"], 0)
        self.assertEqual(activation_status(principal)["runnable_enabled_count"], 0)

    def test_legacy_enabled_adapter_is_not_runnable_without_ci_attestation(self):
        principal = {"type": "user", "user_id": "owner-a"}
        adapter_id = "deterministic_reasoning"
        self.db.execute(
            "INSERT INTO ai6_adapter_activation (owner_id, adapter_id, enabled) VALUES (?, ?, 1)",
            ("user:owner-a", adapter_id),
        )
        self.db.commit()
        status = activation_status(principal)
        record = next(item for item in status["adapters"] if item["adapter_id"] == adapter_id)
        self.assertTrue(record["enabled"])
        self.assertFalse(record["validated"])
        self.assertFalse(record["activation_eligible"])
        with self.assertRaises(HTTPException) as blocked:
            require_enabled_adapters(principal, [adapter_id])
        self.assertEqual(blocked.exception.status_code, 409)

    def test_unvalidated_adapter_cannot_be_activated(self):
        with self.assertRaises(HTTPException) as error:
            set_adapter_activation(
                {"type": "service"}, "arbitrary_code_execution", True,
                "ENABLE arbitrary_code_execution"
            )
        self.assertEqual(error.exception.status_code, 409)

    def test_gated_run_stays_blocked_until_ci_attestation_and_owner_activation(self):
        principal = {"type": "user", "user_id": "owner-run"}
        body = AI6AssessmentIn(
            task="Проверь риск",
            collective_review=AI6CollectiveReviewIn(perspectives=["risk"]),
        )
        with patch("backend.app.cognitive_core.build_ai6_assessment") as builder:
            with self.assertRaises(HTTPException) as blocked:
                run_activated_ai6_adapters(body, principal)
            self.assertEqual(blocked.exception.status_code, 409)
            builder.assert_not_called()

    def test_assessment_gate_maps_each_explicit_typed_adapter(self):
        body = AI6AssessmentIn(
            task="Проверь задачу",
            collective_review=AI6CollectiveReviewIn(perspectives=["risk"]),
            calculations={"expressions": [{"expression": "2+2"}]},
            genesis_plan={},
        )
        self.assertEqual(_assessment_adapter_ids(body), [
            "collective_role_decomposition",
            "deterministic_reasoning",
            "genesis_evolution_plan",
        ])

    def test_batch_rollback_disables_only_current_owner_and_audits_each_change(self):
        owner = {"type": "user", "user_id": "rollback-owner"}
        other = {"type": "user", "user_id": "other-owner"}
        ids = ["deterministic_reasoning", "session_memory_retrieval"]
        for adapter_id in ids:
            self.db.execute(
                "INSERT INTO ai6_adapter_activation (owner_id, adapter_id, enabled) VALUES (?, ?, 1)",
                ("user:rollback-owner", adapter_id),
            )
        self.db.execute(
            "INSERT INTO ai6_adapter_activation (owner_id, adapter_id, enabled) VALUES (?, ?, 1)",
            ("user:other-owner", "deterministic_reasoning"),
        )
        self.db.commit()

        with self.assertRaises(HTTPException) as bad_confirmation:
            disable_all_ai6_adapters(owner, "yes")
        self.assertEqual(bad_confirmation.exception.status_code, 422)

        result = disable_all_ai6_adapters(
            owner, "DISABLE ALL 12 AI6 ADAPTERS", "Rollback verification test"
        )
        self.assertTrue(result["verified"])
        self.assertEqual(result["disabled_count"], 2)
        self.assertEqual(result["enabled_count"], 0)
        self.assertEqual(result["audit_records_created"], 2)
        self.assertEqual(activation_status(owner)["enabled_count"], 0)
        self.assertEqual(activation_status(other)["enabled_count"], 1)
        audit = activation_audit(owner, limit=20)
        self.assertEqual(audit["count"], 2)
        self.assertTrue(all(item["action"] == "disabled" for item in audit["items"]))

    def test_batch_rollback_acquires_write_lock_before_reading_enabled_rows(self):
        owner = {"type": "user", "user_id": "rollback-lock"}
        self.db.execute(
            "INSERT INTO ai6_adapter_activation (owner_id, adapter_id, enabled) VALUES (?, ?, 1)",
            ("user:rollback-lock", "deterministic_reasoning"),
        )
        self.db.commit()
        statements = []
        self.db.set_trace_callback(statements.append)

        disable_all_ai6_adapters(owner, "DISABLE ALL 12 AI6 ADAPTERS")

        self.db.set_trace_callback(None)
        begin_index = next(i for i, sql in enumerate(statements) if sql.strip().upper() == "BEGIN IMMEDIATE")
        select_index = next(i for i, sql in enumerate(statements) if "SELECT adapter_id FROM ai6_adapter_activation" in sql)
        self.assertLess(begin_index, select_index)

    def test_batch_rollback_is_atomic_when_audit_write_fails(self):
        owner = {"type": "user", "user_id": "rollback-atomic"}
        ids = ["deterministic_reasoning", "session_memory_retrieval"]
        for adapter_id in ids:
            self.db.execute(
                "INSERT INTO ai6_adapter_activation (owner_id, adapter_id, enabled) VALUES (?, ?, 1)",
                ("user:rollback-atomic", adapter_id),
            )
        self.db.commit()

        with patch("backend.app.ai6_activation._audit", side_effect=RuntimeError("audit write failed")):
            with self.assertRaises(RuntimeError):
                disable_all_ai6_adapters(owner, "DISABLE ALL 12 AI6 ADAPTERS")

        self.assertEqual(activation_status(owner)["enabled_count"], 2)
        self.assertEqual(activation_audit(owner, limit=20)["count"], 0)

    def test_controlled_activation_routes_exist_without_replacing_legacy_routes(self):
        paths = {route.path for route in router.routes}
        self.assertIn("/v1/cognition/ai6/activation/status", paths)
        self.assertIn("/v1/cognition/ai6/activation/audit", paths)
        self.assertIn("/v1/cognition/ai6/activation/enable", paths)
        self.assertIn("/v1/cognition/ai6/activation/enable-all", paths)
        self.assertIn("/v1/cognition/ai6/activation/disable-all", paths)
        self.assertIn("/v1/cognition/ai6/activation/disable", paths)
        self.assertIn("/v1/cognition/ai6/run", paths)
        self.assertIn("/v1/cognition/ai6/run/memory", paths)
        self.assertIn("/v1/cognition/ai6/run/context", paths)
        self.assertIn("/v1/cognition/ai6/assess", paths)
        self.assertIn("/v1/cognition/ai6/coordinate", paths)


if __name__ == "__main__":
    unittest.main()
