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
        with patch.object(proactive_dialogue, "client", fake), patch.object(
            proactive_dialogue, "build_companion_context", return_value="verified task context"
        ) as context_builder:
            result = proactive_dialogue.suggest_next_steps(
                proactive_dialogue.SuggestionsIn(
                    recent_dialogue="Нужно улучшить проект VERSAL.",
                    current_goal="Продолжить проект",
                    session_id="signed-session",
                )
            )
        self.assertEqual(len(result["suggestions"]), 3)
        self.assertEqual(len(set(result["suggestions"])), 3)
        self.assertTrue(result["context_used"])
        self.assertFalse(result["auto_executed"])
        self.assertFalse(result["memory_written"])
        context_builder.assert_called_once_with("signed-session", "Продолжить проект")

    def test_context_is_scoped_to_the_supplied_session(self):
        captured = {}
        def create(**kwargs):
            captured["input"] = kwargs["input"]
            return SimpleNamespace(output_text='{"suggestions":[],"reason":"Нет очевидного шага."}')
        fake = SimpleNamespace(responses=SimpleNamespace(create=create))
        with patch.object(proactive_dialogue, "client", fake), patch.object(
            proactive_dialogue, "build_companion_context", return_value="SESSION_ONLY_CONTEXT"
        ):
            result = proactive_dialogue.suggest_next_steps(
                proactive_dialogue.SuggestionsIn(
                    recent_dialogue="Продолжаем.",
                    session_id="session-a",
                )
            )
        self.assertIn("SESSION_ONLY_CONTEXT", captured["input"])
        self.assertTrue(result["context_used"])

    def test_missing_provider_returns_503(self):
        with patch.object(proactive_dialogue, "client", None):
            with self.assertRaises(HTTPException) as raised:
                proactive_dialogue.suggest_next_steps(
                    proactive_dialogue.SuggestionsIn(
                        recent_dialogue="Продолжаем проект.",
                        session_id="signed-session",
                    )
                )
        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
