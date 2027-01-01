import unittest

from backend.app.main import ChatIn


class ChatDefaultsTests(unittest.TestCase):
    def test_chat_defaults_to_medium_reasoning(self):
        body = ChatIn(message="Привет")
        self.assertEqual(body.model, "gpt-6-luna")
        self.assertEqual(body.reasoning_effort, "medium")

    def test_deeper_reasoning_remains_available_when_requested(self):
        body = ChatIn(message="Проведи глубокий аудит", reasoning_effort="xhigh")
        self.assertEqual(body.reasoning_effort, "xhigh")


if __name__ == "__main__":
    unittest.main()
