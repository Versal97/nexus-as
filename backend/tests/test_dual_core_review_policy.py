import unittest

from backend.app.dual_core import should_use_astra_review


class DualCoreReviewPolicyTests(unittest.TestCase):
    def test_explicit_request_always_uses_astra(self):
        self.assertTrue(should_use_astra_review("Привет", explicitly_requested=True))

    def test_high_and_critical_stakes_use_astra(self):
        self.assertTrue(should_use_astra_review("Обычный вопрос", stakes="high"))
        self.assertTrue(should_use_astra_review("Обычный вопрос", stakes="critical"))

    def test_engineering_and_intelligence_tasks_use_astra_automatically(self):
        self.assertTrue(should_use_astra_review("Проверь архитектуру backend и исправь ошибку"))
        self.assertTrue(should_use_astra_review("Разработай алгоритм самообучения VERSAL"))
        self.assertTrue(should_use_astra_review("Review this Python API integration"))

    def test_long_complex_request_uses_astra(self):
        self.assertTrue(should_use_astra_review("подробный запрос " * 100))

    def test_ordinary_short_chat_does_not_spend_second_call(self):
        self.assertFalse(should_use_astra_review("Привет! Как дела?"))
        self.assertFalse(should_use_astra_review("Расскажи короткий анекдот."))


if __name__ == "__main__":
    unittest.main()
