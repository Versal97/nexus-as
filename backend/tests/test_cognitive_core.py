import unittest

from backend.app import cognitive_core


class CognitiveCoreTests(unittest.TestCase):
    def test_status_exposes_five_stages_and_explicit_limitations(self):
        status = cognitive_core.build_status()
        self.assertEqual(status["name"], "VERSAL COGNITIVE CORE")
        self.assertEqual(status["version"], "1.1.0")
        self.assertEqual(status["companion_layer"], "1.1.0")
        self.assertTrue(status["capabilities"]["consistent_companion_persona"])
        self.assertTrue(status["capabilities"]["contextual_initiative"])
        self.assertEqual(
            [stage["id"] for stage in status["stages"]],
            ["perceive", "understand", "anticipate", "act", "empathize"],
        )
        self.assertTrue(status["integrated_into_chat"])
        self.assertFalse(status["limitations"]["consciousness_or_subjective_feelings"])
        self.assertFalse(status["limitations"]["physical_senses_without_connected_tools"])
        self.assertTrue(status["human_approval_required_for_external_or_irreversible_actions"])

    def test_guidance_only_lists_channels_available_for_the_request(self):
        text_only = cognitive_core.build_cognitive_guidance("Привет")
        self.assertIn("ДОСТУПНЫЕ КАНАЛЫ", text_only)
        self.assertIn("текст", text_only)
        self.assertNotIn("приложенное изображение", text_only)
        self.assertNotIn("результаты веб-поиска", text_only)

        multimodal = cognitive_core.build_cognitive_guidance(
            "Что на фото?", has_image=True, web_search=True
        )
        self.assertIn("приложенное изображение", multimodal)
        self.assertIn("результаты веб-поиска", multimodal)

    def test_companion_layer_is_proactive_but_respects_user_agency(self):
        guidance = cognitive_core.build_cognitive_guidance("Продолжим проект")
        self.assertIn("VERSAL COMPANION LAYER 1.1", guidance)
        self.assertIn("Проявляй уместную инициативу", guidance)
        self.assertIn("не манипулируй", guidance)
        self.assertIn("без предусмотренного явного подтверждения", guidance)
        self.assertIn("не делай скрытую непрерывную запись", guidance.casefold())
        self.assertIn("не меняй модельные веса", guidance.casefold())

    def test_guidance_requires_verification_and_permission_checks(self):
        guidance = cognitive_core.build_cognitive_guidance("Проверь задачу")
        self.assertIn("проверь результат", guidance.casefold())
        self.assertIn("не заявляй об успехе", guidance.casefold())
        self.assertIn("подтверждение", guidance.casefold())
        self.assertIn("не утверждай, что у ИИ есть субъективные чувства", guidance)


if __name__ == "__main__":
    unittest.main()
