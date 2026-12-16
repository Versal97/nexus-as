import unittest

from backend.app.brain import build_instructions
from backend.app.cognitive_engine import COGNITIVE_PROTOCOL, add_cognitive_protocol


class CognitiveEngineTests(unittest.TestCase):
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
