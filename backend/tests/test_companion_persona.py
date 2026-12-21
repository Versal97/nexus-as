import unittest

from backend.app.companion_persona import build_companion_persona_guidance, build_direct_abuse_reaction


class CompanionPersonaTests(unittest.TestCase):
    def test_guidance_has_natural_companion_behavior_and_clear_boundaries(self):
        text = build_companion_persona_guidance(["steps", "verify"])
        self.assertIn("Говори по-человечески", text)
        self.assertIn("не более одного", text)
        self.assertIn("человеческие чувства", text)
        self.assertIn("явного разрешения", text)
        self.assertIn("steps, verify", text)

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


    def test_direct_profanity_gets_an_immediate_deterministic_retort(self):
        reaction = build_direct_abuse_reaction("пошла нахуй")
        self.assertIn("иди нахуй", reaction)
        self.assertIn("блядь", reaction)

    def test_direct_profanity_variants_are_recognized(self):
        self.assertTrue(build_direct_abuse_reaction("Да иди ты нахуй!"))
        self.assertTrue(build_direct_abuse_reaction("Отъебись уже"))

    def test_quoted_or_discussed_profanity_does_not_trigger_a_retort(self):
        self.assertEqual(build_direct_abuse_reaction("Что значит «пошла нахуй»?"), "")
        self.assertEqual(build_direct_abuse_reaction("Если мне пишут пошла нахуй, как ответить?"), "")

    def test_profanity_about_a_situation_does_not_trigger_a_personal_retort(self):
        self.assertEqual(build_direct_abuse_reaction("Это полный пиздец"), "")


if __name__ == "__main__":
    unittest.main()
