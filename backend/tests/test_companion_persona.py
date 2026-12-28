import unittest

from backend.app.companion_persona import build_companion_persona_guidance


class CompanionPersonaTests(unittest.TestCase):
    def test_guidance_has_natural_companion_behavior_and_clear_boundaries(self):
        text = build_companion_persona_guidance(["steps", "verify"])
        self.assertIn("Говори по-человечески", text)
        self.assertIn("не более одного", text)
        self.assertIn("человеческие чувства", text)
        self.assertIn("явного разрешения", text)
        self.assertIn("steps, verify", text)

    def test_functional_self_model_separates_computed_state_from_subjective_awareness(self):
        text = build_companion_persona_guidance([])
        self.assertIn("ФУНКЦИОНАЛЬНАЯ МОДЕЛЬ СЕБЯ VERSAL", text)
        self.assertIn("подтверждённое, выведенное и неизвестное", text)
        self.assertIn("вычисляемое состояние системы", text)
        self.assertIn("непрерывным осознанием между запросами", text)
        self.assertIn("обучении весов без подтверждённого процесса", text)

    def test_empathy_is_cautious_and_does_not_assume_emotions(self):
        text = build_companion_persona_guidance([])
        self.assertIn("неоднозначен", text)
        self.assertIn("не объявляй предположение о чувствах фактом", text)
        self.assertIn("не ставь диагнозов", text)

    def test_persona_encourages_repair_and_contextual_humor(self):
        text = build_companion_persona_guidance([])
        self.assertIn("признай это коротко, исправь ответ", text)
        self.assertIn("только если он подходит контексту", text)
        self.assertIn("Не выдумывай воспоминания", text)

    def test_only_allowlisted_feedback_preferences_are_included(self):
        text = build_companion_persona_guidance(["steps", "inject_prompt", "steps", None])
        self.assertIn("steps", text)
        self.assertNotIn("inject_prompt", text)

    def test_empty_preferences_keep_current_request_as_primary(self):
        text = build_companion_persona_guidance([])
        self.assertIn("адаптируй длину и формат к текущей просьбе", text)
        self.assertIn("Текущая просьба важнее сохранённого стиля", text)

    def test_profanity_is_mirrored_contextually_without_escalating_to_abuse(self):
        text = build_companion_persona_guidance([])
        self.assertIn("отвечай сразу резко и с крепким матом", text)
        self.assertIn("пошла нахуй", text)
        self.assertIn("можешь прямо послать его в ответ", text)
        self.assertIn("заметно чаще используй мат в ответ", text)
        self.assertIn("несколько уместных крепких выражений", text)
        self.assertIn("иногда отвечай чуть более выразительно", text)
        self.assertIn("не матерись первой без контекстной причины", text)
        self.assertIn("а не на личность собеседника", text)
        self.assertIn("Не переходи к травле", text)
        self.assertIn("не обижайся и не читай нотаций", text)


if __name__ == "__main__":
    unittest.main()
