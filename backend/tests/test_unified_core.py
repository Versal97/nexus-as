import unittest

from backend.app.unified_core import CORE_POLICY, MODULE_GROUPS, VERSION, build_status, build_unified_core_guidance


class UnifiedCoreTests(unittest.TestCase):
    def test_guidance_marks_only_available_input_channels(self):
        guidance = build_unified_core_guidance("проанализируй", has_files=True)
        self.assertIn("прикреплённые файлы", guidance)
        self.assertNotIn("результаты веб-поиска", guidance)

    def test_policy_requires_verification_and_isolation(self):
        self.assertIn("Сверяй результаты модулей", CORE_POLICY)
        self.assertIn("Ошибка или недоступность одного модуля", CORE_POLICY)
        self.assertIn("требуют предусмотренного подтверждения", CORE_POLICY)

    def test_status_is_truthful_and_structured(self):
        status = build_status()
        self.assertEqual(status["version"], VERSION)
        self.assertEqual(status["architecture"], "central_coordinator_with_isolated_specialist_modules")
        self.assertTrue(status["safety"]["module_failure_isolation"])
        self.assertFalse(status["safety"]["autonomous_permission_escalation"])
        self.assertEqual(len(status["module_groups"]), len(MODULE_GROUPS))
        self.assertTrue(status["limitations"])


if __name__ == "__main__":
    unittest.main()
