import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import proactive_dialogue


class ProactiveDialogueTests(unittest.TestCase):
    def test_returns_bounded_suggestions_without_side_effects(self):
        fake = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(
            output_text=json.dumps({
                "suggestions": ["Проверить тесты", "Сравнить варианты", "Сохранить решение", "Лишний пункт"],
                "reason": "В диалоге есть незавершённый проект.",
            }, ensure_ascii=False)
        )))
        with patch.object(proactive_dialogue, "client", fake):
            result = proactive_dialogue.suggest_next_steps(
                proactive_dialogue.SuggestionsIn(recent_dialogue="Нужно улучшить проект VERSAL.")
            )
        self.assertEqual(len(result["suggestions"]), 3)
        self.assertFalse(result["auto_executed"])
        self.assertFalse(result["memory_written"])

    def test_missing_provider_returns_503(self):
        with patch.object(proactive_dialogue, "client", None):
            with self.assertRaises(HTTPException) as raised:
                proactive_dialogue.suggest_next_steps(
                    proactive_dialogue.SuggestionsIn(recent_dialogue="Продолжаем проект.")
                )
        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
