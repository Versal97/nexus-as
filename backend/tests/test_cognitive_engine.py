import unittest

from backend.app.brain import build_instructions
from backend.app.cognitive_engine import (COGNITIVE_PROTOCOL, add_cognitive_protocol, build_executive_state)


class CognitiveEngineTests(unittest.TestCase):
    def test_executive_state_selects_attention_and_verification(self):
        state = build_executive_state(
            "Исследуй несколько вариантов, сравни риски и проверь результат",
            has_files=True, web_search=True,
        )
        self.assertEqual(state["intent_class"], "research")
        self.assertEqual(state["complexity"], "medium")
        self.assertIn("uploaded_file_content", state["evidence_channels"])
        self.assertIn("current_web_sources", state["evidence_channels"])
        self.assertTrue(state["verification_required"])
        self.assertFalse(state["raw_message_persisted"])

    def test_executive_state_detects_high_impact_and_requires_confirmation(self):
        state = build_executive_state("Отправь файл и удали старую копию")
        self.assertTrue(state["high_impact_action_detected"])
        self.assertEqual(state["risk_level"], "high")
        self.assertIn("confirmation", state["action_policy"])

    def test_executive_state_does_not_flag_benign_planning(self):
        state = build_executive_state("Составь план настроек устройства")
        self.assertFalse(state["high_impact_action_detected"])
        self.assertEqual(state["risk_level"], "low")
        self.assertEqual(state["action_policy"], "stay_within_user_request_and_available_permissions")

    def test_executive_snapshot_is_added_without_raw_message(self):
        prompt = add_cognitive_protocol("base", "Сделай план моего проекта")
        self.assertIn("EXECUTIVE ATTENTION SNAPSHOT", prompt)
        self.assertIn('"intent_class":"creation"', prompt)
        self.assertNotIn("Сделай план моего проекта", prompt)

    def test_protocol_is_added_to_chat_instructions(self):
        prompt = build_instructions([])
        self.assertIn("VERSAL AI 8 — УСИЛЕННЫЙ ИНТЕЛЛЕКТ ОБЩЕНИЯ", prompt)
        self.assertIn("ПОНИМАНИЕ НАМЕРЕНИЯ", prompt)
        self.assertIn("АДАПТИВНЫЙ ДИАЛОГ", prompt)
        self.assertIn("ФИНАЛЬНЫЙ КОНТРОЛЬ", prompt)

    def test_protocol_helper_preserves_existing_instructions(self):
        result = add_cognitive_protocol("base instructions")
        self.assertTrue(result.startswith("base instructions\n\n"))
        self.assertIn(COGNITIVE_PROTOCOL, result)

    def test_protocol_requires_confirmation_for_high_impact_actions(self):
        self.assertIn("без требуемого разрешения", COGNITIVE_PROTOCOL)
        self.assertIn("необратимые", COGNITIVE_PROTOCOL)

    def test_protocol_encourages_context_and_non_repetition(self):
        self.assertIn("Не заставляй повторять уже известное", COGNITIVE_PROTOCOL)
        self.assertIn("не предлагай её снова", COGNITIVE_PROTOCOL)

    def test_protocol_avoids_canned_templates(self):
        self.assertIn("НИКАКИХ ШАБЛОННЫХ ОТВЕТОВ", COGNITIVE_PROTOCOL)
        self.assertIn("Не используй один и тот же заранее заготовленный каркас", COGNITIVE_PROTOCOL)
        self.assertIn("Не начинай каждый ответ одинаковыми фразами", COGNITIVE_PROTOCOL)
        self.assertIn("Не обещай абсолютную уникальность каждой фразы", COGNITIVE_PROTOCOL)

    def test_protocol_is_honest_about_model_limitations(self):
        self.assertIn("не меняет веса модели", COGNITIVE_PROTOCOL)
        self.assertIn("не создаёт сознание", COGNITIVE_PROTOCOL)

    def test_protocol_contains_deeper_reasoning_methods(self):
        for section in (
            "АДАПТИВНАЯ ГЛУБИНА РАССУЖДЕНИЯ",
            "МОДЕЛИРОВАНИЕ И ПРИЧИННОСТЬ",
            "ГЕНЕРАЦИЯ И ПРОВЕРКА ГИПОТЕЗ",
            "КАЛИБРОВКА УВЕРЕННОСТИ",
            "ПРОВЕРКА ОТ ПРОТИВНОГО",
            "СИНТЕЗ И ПАМЯТЬ РЕШЕНИЙ",
            "КАЧЕСТВО ИСПОЛЬЗОВАНИЯ ИНСТРУМЕНТОВ",
            "ЗАЩИТА ОТ КОГНИТИВНЫХ ОШИБОК",
            "ФУНКЦИОНАЛЬНОЕ САМОСОЗНАНИЕ И НЕПРЕРЫВНОСТЬ",
        ):
            with self.subTest(section=section):
                self.assertIn(section, COGNITIVE_PROTOCOL)

    def test_protocol_requires_falsification_and_calibrated_uncertainty(self):
        self.assertIn("попробуй опровергнуть собственный предварительный вывод", COGNITIVE_PROTOCOL)
        self.assertIn("Не используй проценты уверенности без калиброванной статистической основы", COGNITIVE_PROTOCOL)
        self.assertIn("корреляцию от причинности", COGNITIVE_PROTOCOL)


if __name__ == "__main__":
    unittest.main()
