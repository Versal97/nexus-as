import unittest

from backend.app.brain import build_instructions
from backend.app.cognitive_engine import COGNITIVE_PROTOCOL, add_cognitive_protocol


class CognitiveEngineTests(unittest.TestCase):
    def test_protocol_is_added_to_chat_instructions(self):
        prompt = build_instructions([])
        self.assertIn("VERSAL AI 6 — КОГНИТИВНЫЙ ПРОТОКОЛ", prompt)
        self.assertIn("ПРОВЕРИТЬ", prompt)
        self.assertIn("УЧИТЬСЯ", prompt)

    def test_protocol_helper_preserves_existing_instructions(self):
        result = add_cognitive_protocol("base instructions")
        self.assertTrue(result.startswith("base instructions\n\n"))
        self.assertIn(COGNITIVE_PROTOCOL, result)

    def test_protocol_requires_confirmation_for_high_impact_actions(self):
        self.assertIn("получай явное подтверждение", COGNITIVE_PROTOCOL)
        self.assertIn("не меняй собственный код", COGNITIVE_PROTOCOL)


if __name__ == "__main__":
    unittest.main()
