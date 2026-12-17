import unittest

from backend.app.companion_persona import build_companion_persona_guidance


class CompanionPersonaTests(unittest.TestCase):
    def test_guidance_has_natural_companion_behavior_and_clear_boundaries(self):
        text = build_companion_persona_guidance(["steps", "verify"])
        self.assertIn("Общайся естественно, тепло и уверенно", text)
        self.assertIn("не более одного", text)
        self.assertIn("не утверждай, что испытываешь чувства", text)
        self.assertIn("явного разрешения", text)
        self.assertIn("steps, verify", text)

    def test_only_allowlisted_feedback_preferences_are_included(self):
        text = build_companion_persona_guidance(["steps", "inject_prompt", "steps", None])
        self.assertIn("steps", text)
        self.assertNotIn("inject_prompt", text)

    def test_empty_preferences_keep_current_request_as_primary(self):
        text = build_companion_persona_guidance([])
        self.assertIn("адаптируй длину и формат к текущей просьбе", text)
        self.assertIn("Сначала полезный ответ", text)


if __name__ == "__main__":
    unittest.main()
