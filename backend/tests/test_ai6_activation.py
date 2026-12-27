import sqlite3
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app.ai6_activation import (
    activation_audit,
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

    def test_all_validated_adapters_start_disabled_and_chat_routing_stays_off(self):
        status = activation_status({"type": "user", "user_id": "owner-a"})
        self.assertEqual(status["validated_adapter_count"], 12)
        self.assertEqual(status["enabled_count"], 0)
        self.assertEqual(status["enabled_adapter_ids"], [])
        self.assertFalse(status["automatic_chat_routing"])
        self.assertEqual(len(validated_adapter_ids()), 12)

    def test_batch_enable_requires_exact_confirmation_and_enables_all_12_atomically(self):
        principal = {"type": "user", "user_id": "owner-batch"}
        with self.assertRaises(HTTPException) as error:
            enable_all_validated_adapters(principal, "yes")
        self.assertEqual(error.exception.status_code, 422)

        result = enable_all_validated_adapters(
            principal, "ENABLE ALL 12 AI6 ADAPTERS", "Approved batch activation"
        )
        self.assertTrue(result["verified"])
        self.assertEqual(result["enabled_count"], 12)
        self.assertEqual(result["validated_adapter_count"], 12)
        status = activation_status(principal)
        self.assertEqual(status["enabled_count"], 12)
        self.assertEqual(len(status["enabled_adapter_ids"]), 12)
        audit = activation_audit(principal, limit=20)
        self.assertEqual(sum(item["action"] == "enabled" for item in audit["items"]), 12)
        self.assertEqual(activation_status({"type": "user", "user_id": "other"})["enabled_count"], 0)

    def test_exact_owner_confirmation_is_required_to_enable_and_disable(self):
        principal = {"type": "user", "user_id": "owner-a"}
        adapter_id = "collective_role_decomposition"
        with self.assertRaises(HTTPException) as error:
            set_adapter_activation(principal, adapter_id, True, "yes")
        self.assertEqual(error.exception.status_code, 422)

        enabled = set_adapter_activation(
            principal, adapter_id, True, "ENABLE " + adapter_id, "Owner-approved test"
        )
        self.assertTrue(enabled["enabled"])
        self.assertTrue(enabled["audit_recorded"])
        require_enabled_adapters(principal, [adapter_id], "test")

        disabled = set_adapter_activation(
            principal, adapter_id, False, "DISABLE " + adapter_id, "Rollback test"
        )
        self.assertFalse(disabled["enabled"])
        with self.assertRaises(HTTPException) as blocked:
            require_enabled_adapters(principal, [adapter_id], "test")
        self.assertEqual(blocked.exception.status_code, 409)

        audit = activation_audit(principal)
        actions = [item["action"] for item in audit["items"]]
        self.assertIn("enabled", actions)
        self.assertIn("disabled", actions)
        self.assertIn("blocked_test", actions)

    def test_activation_isolated_between_authenticated_owners(self):
        adapter_id = "deterministic_reasoning"
        owner_a = {"type": "user", "user_id": "owner-a"}
        owner_b = {"type": "user", "user_id": "owner-b"}
        set_adapter_activation(owner_a, adapter_id, True, "ENABLE " + adapter_id)

        self.assertFalse(activation_status(owner_a)["adapters"][0]["validated"])
        self.assertTrue(activation_status(owner_a)["adapters"][0]["activation_eligible"])
        self.assertEqual(
            activation_status(owner_a)["validation_basis"],
            "declared_contract_test_allowlist; CI success is tracked separately and is not inferred by this runtime endpoint",
        )
        enabled_a = set(activation_status(owner_a)["enabled_adapter_ids"])
        enabled_b = set(activation_status(owner_b)["enabled_adapter_ids"])
        self.assertIn(adapter_id, enabled_a)
        self.assertNotIn(adapter_id, enabled_b)
        with self.assertRaises(HTTPException) as blocked:
            require_enabled_adapters(owner_b, [adapter_id])
        self.assertEqual(blocked.exception.status_code, 409)

    def test_unvalidated_adapter_cannot_be_activated(self):
        with self.assertRaises(HTTPException) as error:
            set_adapter_activation(
                {"type": "service"}, "arbitrary_code_execution", True,
                "ENABLE arbitrary_code_execution"
            )
        self.assertEqual(error.exception.status_code, 422)

    def test_gated_run_blocks_until_enabled_then_calls_only_explicit_assessment(self):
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

            adapter_id = "collective_role_decomposition"
            set_adapter_activation(principal, adapter_id, True, "ENABLE " + adapter_id)
            builder.return_value = {"checks": [], "execution": {"provider_calls": 0}}
            result = run_activated_ai6_adapters(body, principal)

        builder.assert_called_once_with(body)
        self.assertEqual(result["activation"]["authorized_adapter_ids"], [adapter_id])
        self.assertFalse(result["activation"]["automatic_chat_routing"])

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

    def test_controlled_activation_routes_exist_without_replacing_legacy_routes(self):
        paths = {route.path for route in router.routes}
        self.assertIn("/v1/cognition/ai6/activation/status", paths)
        self.assertIn("/v1/cognition/ai6/activation/audit", paths)
        self.assertIn("/v1/cognition/ai6/activation/enable", paths)
        self.assertIn("/v1/cognition/ai6/activation/enable-all", paths)
        self.assertIn("/v1/cognition/ai6/activation/disable", paths)
        self.assertIn("/v1/cognition/ai6/run", paths)
        self.assertIn("/v1/cognition/ai6/run/memory", paths)
        self.assertIn("/v1/cognition/ai6/run/context", paths)
        self.assertIn("/v1/cognition/ai6/assess", paths)
        self.assertIn("/v1/cognition/ai6/coordinate", paths)


if __name__ == "__main__":
    unittest.main()
