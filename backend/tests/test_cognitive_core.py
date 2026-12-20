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
        self.assertTrue(status["capabilities"]["adaptive_device_speech_control"])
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

    def test_chat_guidance_includes_task_aware_ai6_routing_and_safety_lenses(self):
        guidance = cognitive_core.build_cognitive_guidance("Проверь задачу")
        self.assertIn("VERSAL AI 6 TASK ROUTING", guidance)
        self.assertIn("metacognition (governance, safety)", guidance)
        self.assertIn("не выполнение модулей", guidance)
        self.assertIn("не утверждай, что маршрутизация сама по себе выполнила проверку", guidance)

    def test_companion_layer_is_proactive_but_respects_user_agency(self):
        guidance = cognitive_core.build_cognitive_guidance("Продолжим проект")
        self.assertIn("VERSAL COMPANION LAYER 1.1", guidance)
        self.assertIn("Проявляй уместную инициативу", guidance)
        self.assertIn("не манипулируй", guidance)
        self.assertIn("без предусмотренного явного подтверждения", guidance)
        self.assertIn("не делай скрытую непрерывную запись", guidance.casefold())
        self.assertIn("не меняй модельные веса", guidance.casefold())

    def test_device_speech_plan_is_deterministic_and_never_calls_paid_providers(self):
        plan = cognitive_core.build_speech_control_plan(
            "Привет, VERSAL!", voice="shimmer", speed=9, pitch=-30,
            intensity=200, timbre=40, emotion="happy",
        )
        self.assertEqual(plan["engine"], "browser_speech_synthesis")
        self.assertEqual(plan["core"], "VERSAL COGNITIVE CORE")
        self.assertEqual(plan["language"], "ru-RU")
        self.assertEqual(plan["rate"], 2.0)
        self.assertEqual(plan["pitch"], 0.5)
        self.assertEqual(plan["volume"], 1.0)
        self.assertEqual(plan["timbre_requested"], 40)
        self.assertFalse(plan["timbre_effect_supported"])
        self.assertEqual(plan["voice_preference"], "feminine")
        self.assertEqual(plan["provider_calls"], 0)
        self.assertFalse(plan["paid_api_required"])
        self.assertTrue(plan["device_local_synthesis"])
        self.assertTrue(plan["limitations"])

    def test_device_speech_plan_detects_english_and_clamps_settings(self):
        plan = cognitive_core.build_speech_control_plan(
            "Hello, how are you?", voice="onyx", accent_mode="natural",
            speed=0.1, pitch=12, intensity=-100,
        )
        self.assertEqual(plan["language"], "en-US")
        self.assertEqual(plan["rate"], 0.5)
        self.assertEqual(plan["pitch"], 1.5)
        self.assertEqual(plan["volume"], 0.62)
        self.assertEqual(plan["voice_preference"], "masculine")
        self.assertEqual(plan["delivery"], "curious")

    def test_device_speech_plan_rejects_empty_text(self):
        with self.assertRaises(ValueError):
            cognitive_core.build_speech_control_plan("   ")

    def test_guidance_requires_verification_and_permission_checks(self):
        guidance = cognitive_core.build_cognitive_guidance("Проверь задачу")
        self.assertIn("проверь результат", guidance.casefold())
        self.assertIn("не заявляй об успехе", guidance.casefold())
        self.assertIn("подтверждение", guidance.casefold())
        self.assertIn("не утверждай, что у ИИ есть субъективные чувства", guidance)


    def test_speech_settings_are_owner_scoped_and_provider_free(self):
        import sqlite3
        from unittest.mock import patch

        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        owner_a = {"type": "user", "user_id": "account-a"}
        owner_b = {"type": "user", "user_id": "account-b"}
        with patch.object(cognitive_core, "connect", return_value=db):
            defaults = cognitive_core.get_device_speech_settings(owner_a)
            self.assertEqual(defaults["settings"]["voice"], "shimmer")
            self.assertEqual(defaults["provider_calls"], 0)
            self.assertFalse(defaults["paid_services_enabled"])

            saved = cognitive_core.update_device_speech_settings(
                cognitive_core.SpeechSettingsIn(
                    voice="coral", accent_mode="neutral_ru", speed=1.1,
                    pitch=-3, intensity=12, timbre=0, emotion="neutral"
                ),
                owner_a,
            )
            self.assertEqual(saved["settings"]["voice"], "coral")
            self.assertEqual(saved["provider_calls"], 0)

            owner_a_settings = cognitive_core.get_device_speech_settings(owner_a)
            owner_b_settings = cognitive_core.get_device_speech_settings(owner_b)
        self.assertEqual(owner_a_settings["settings"]["accent_mode"], "neutral_ru")
        self.assertEqual(owner_a_settings["settings"]["source"], "saved")
        self.assertEqual(owner_b_settings["settings"]["voice"], "shimmer")
        self.assertEqual(owner_b_settings["settings"]["source"], "defaults")
        db.close()

    def test_speech_settings_reject_out_of_range_values(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            cognitive_core.SpeechSettingsIn(speed=2.5)
        with self.assertRaises(ValidationError):
            cognitive_core.SpeechSettingsIn(pitch=13)
        with self.assertRaises(ValidationError):
            cognitive_core.SpeechSettingsIn(voice="not-a-device-voice")

    def test_saved_speech_plan_uses_saved_profile_without_provider(self):
        import sqlite3
        from unittest.mock import patch

        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        principal = {"type": "service"}
        with patch.object(cognitive_core, "connect", return_value=db):
            cognitive_core.update_device_speech_settings(
                cognitive_core.SpeechSettingsIn(
                    voice="onyx", accent_mode="natural", speed=1.25,
                    pitch=4, intensity=10, timbre=0, emotion="happy"
                ),
                principal,
            )
            result = cognitive_core.build_saved_device_speech_plan(
                cognitive_core.SpeechPlanIn(text="Hello VERSAL!"),
                principal,
            )
        self.assertEqual(result["plan"]["voice_preference"], "masculine")
        self.assertEqual(result["plan"]["provider_calls"], 0)
        self.assertTrue(result["plan"]["device_local_synthesis"])
        self.assertEqual(result["settings_source"], "saved")
        db.close()


    def test_speech_settings_routes_are_registered_on_cognitive_router(self):
        paths = {route.path for route in cognitive_core.router.routes}
        self.assertIn("/v1/cognition/speech/settings", paths)
        self.assertIn("/v1/cognition/speech/plan", paths)


if __name__ == "__main__":
    unittest.main()
