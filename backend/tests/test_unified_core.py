import unittest

from backend.app.unified_core import (
    CORE_POLICY,
    MODULE_GROUPS,
    VERSION,
    build_status,
    build_unified_core_guidance,
)


class UnifiedCoreTests(unittest.TestCase):
    def test_guidance_marks_only_available_input_channels(self):
        guidance = build_unified_core_guidance("проанализируй", has_files=True)
        self.assertIn("прикреплённые файлы", guidance)
        self.assertNotIn("веб-поиск", guidance)

    def test_policy_requires_verification_and_isolation(self):
        self.assertIn("Сверяй результаты модулей", CORE_POLICY)
        self.assertIn("Ошибка или недоступность одного модуля", CORE_POLICY)
        self.assertIn("требуют предусмотренного подтверждения", CORE_POLICY)

    def test_status_uses_live_routes_and_reports_missing_endpoints(self):
        routes = ["/v1/chat", "/v1/reasoning/status", "/v1/reasoning/calculate"]
        status = build_status(routes, provider_configured=False)
        self.assertEqual(status["version"], VERSION)
        self.assertEqual(status["architecture"], "central_coordinator_with_isolated_specialist_modules")
        self.assertTrue(status["safety"]["module_failure_isolation"])
        self.assertFalse(status["safety"]["autonomous_permission_escalation"])
        self.assertEqual(len(status["groups"]), len(MODULE_GROUPS))
        cognition = next(group for group in status["groups"] if group["id"] == "cognition")
        reasoning = next(item for item in cognition["capabilities"] if item["id"] == "mathematical_reasoning")
        self.assertEqual(reasoning["status"], "available")
        self.assertIn("/v1/cognitive/council", next(
            item for item in cognition["capabilities"] if item["id"] == "cognitive_council"
        )["missing_endpoints"])
        self.assertTrue(status["limitations"])

    def test_empty_route_table_does_not_claim_available_modules(self):
        status = build_status([], provider_configured=False)
        self.assertTrue(all(group["status"] == "planned" for group in status["groups"]))



    def test_universal_mind_audit_covers_all_major_intelligence_layers(self):
        from backend.app.unified_core import INTEGRATION_ROUTE_GROUPS, build_integration_audit
        routes = [path for group in INTEGRATION_ROUTE_GROUPS.values() for path in group]
        audit = build_integration_audit(routes, provider_configured=False)
        group_ids = {group["id"] for group in audit["groups"]}
        self.assertTrue({
            "self_model_and_metacognition",
            "memory_and_knowledge",
            "deliberation_and_verification",
            "world_model_and_simulation",
            "safe_evolution",
            "multimodal_perception",
            "discovery_engine",
            "universal_skill_genesis",
            "human_approval_gates",
        }.issubset(group_ids))
        self.assertEqual(audit["version"], "1.1.0")
        self.assertEqual(audit["status"], "passed")
        self.assertTrue(audit["checks"]["all_universal_mind_routes_registered"])
        self.assertEqual(
            audit["checks"]["integration_groups_complete"],
            audit["checks"]["integration_groups_total"],
        )
        self.assertEqual(
            audit["checks"]["registered_routes_total"],
            audit["checks"]["required_routes_total"],
        )
        self.assertFalse(audit["checks"]["production_data_modified"])
        self.assertEqual(audit["checks"]["provider_calls"], 0)

    def test_universal_mind_audit_detects_missing_deep_integration(self):
        from backend.app.unified_core import build_integration_audit
        audit = build_integration_audit([
            "/v1/chat",
            "/v1/cognition/status",
            "/v1/companion/cycle",
            "/v1/agent/plan",
            "/v1/agent/execute-plan",
            "/v1/agent/runtime",
            "/v1/unified-core/status",
            "/v1/audio/speech/control",
            "/v1/audio/providers",
        ])
        self.assertEqual(audit["status"], "needs_attention")
        self.assertFalse(audit["checks"]["all_universal_mind_routes_registered"])
        self.assertIn("/v1/self-awareness/benchmark/live", audit["missing_routes"])
        self.assertIn("/v1/world-model/integrity-audit", audit["missing_routes"])
        self.assertIn("/v1/mind-forge/synthesize", audit["missing_routes"])

    def test_integration_audit_passes_only_when_all_critical_routes_exist(self):
        from backend.app.unified_core import build_integration_audit, INTEGRATION_ROUTE_GROUPS
        routes = [path for group in INTEGRATION_ROUTE_GROUPS.values() for path in group]
        audit = build_integration_audit(routes, provider_configured=True)
        self.assertEqual(audit["status"], "passed")
        self.assertTrue(audit["checks"]["all_critical_routes_registered"])
        self.assertEqual(audit["checks"]["provider_calls"], 0)
        self.assertFalse(audit["checks"]["paid_api_required_for_audit"])
        self.assertFalse(audit["checks"]["production_data_modified"])
        self.assertFalse(audit["checks"]["tasks_executed"])
        self.assertFalse(audit["provider_configuration"]["provider_called_by_audit"])

    def test_integration_audit_reports_missing_routes_without_guessing(self):
        from backend.app.unified_core import build_integration_audit
        audit = build_integration_audit(["/v1/chat"], provider_configured=False)
        self.assertEqual(audit["status"], "needs_attention")
        self.assertIn("/v1/cognition/status", audit["missing_routes"])
        self.assertEqual(audit["checks"]["provider_calls"], 0)
        self.assertFalse(audit["provider_configuration"]["model_provider_configured"])


if __name__ == "__main__":
    unittest.main()
