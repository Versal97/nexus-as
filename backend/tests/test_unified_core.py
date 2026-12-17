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


if __name__ == "__main__":
    unittest.main()
