import unittest

from backend.app.main import ChatIn


class ChatSpeedDefaultsTests(unittest.TestCase):
    def test_chat_defaults_to_standard_reasoning_for_lower_latency(self):
        request = ChatIn(message="Привет")
        self.assertEqual(request.reasoning_effort, "medium")

    def test_explicit_deep_reasoning_remains_available(self):
        request = ChatIn(message="Докажи теорему", reasoning_effort="xhigh")
        self.assertEqual(request.reasoning_effort, "xhigh")


if __name__ == "__main__":
    unittest.main()
