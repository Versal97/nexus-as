import unittest

from backend.app.companion_presence import validate_presence


class CompanionPresenceTests(unittest.TestCase):
    def test_normalizes_and_bounds_reflection(self):
        result = validate_presence({
            "conversation_tone": "frustrated",
            "user_goal": "Finish the project",
            "context_summary": "The user is working on an app.",
            "open_loops": ["Check deployment", "", 4],
            "helpful_next_steps": ["Run tests"],
            "clarifying_question": "",
            "confidence": "high",
        })
        self.assertEqual(result["conversation_tone"], "frustrated")
        self.assertEqual(result["open_loops"], ["Check deployment"])
        self.assertEqual(result["confidence"], "high")

    def test_unknown_tone_and_confidence_fall_back(self):
        result = validate_presence({"conversation_tone": "diagnosis", "confidence": "certain"})
        self.assertEqual(result["conversation_tone"], "neutral")
        self.assertEqual(result["confidence"], "low")

    def test_non_object_rejected(self):
        with self.assertRaises(ValueError):
            validate_presence([])


if __name__ == "__main__":
    unittest.main()
