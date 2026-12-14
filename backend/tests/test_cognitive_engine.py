import unittest

from backend.app.brain import build_instructions
from backend.app.cognitive_engine import COGNITIVE_PROTOCOL, add_cognitive_protocol


class CognitiveEngineTests(unittest.TestCase):
    def test_protocol_is_added_to_chat_instructions(self):
        prompt = build_instructions([])
        self.assertIn("VERSAL AI 7 — АВТОНОМНОЕ ОБУЧЕНИЕ И КОНТРОЛЬ КАЧЕСТВА", prompt)
        self.assertIn("ПРОВЕРИТЬ СЕБЯ", prompt)
        self.assertIn("УЧИТЬСЯ НА ОПЫТЕ", prompt)

    def test_protocol_helper_preserves_existing_instructions(self):
        result = add_cognitive_protocol("base instructions")
        self.assertTrue(result.startswith("base instructions\n\n"))
        self.assertIn(COGNITIVE_PROTOCOL, result)

    def test_protocol_requires_confirmation_for_high_impact_actions(self):
        self.assertIn("не меняй собственный production-код", COGNITIVE_PROTOCOL)
        self.assertIn("проверенного процесса", COGNITIVE_PROTOCOL)


if __name__ == "__main__":
    unittest.main()
