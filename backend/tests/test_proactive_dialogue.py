import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import proactive_dialogue


class ProactiveDialogueTests(unittest.TestCase):
    def _fake(self, payload):
        return SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(
            output_text=json.dumps(payload, ensure_ascii=False)
        )))

    def test_returns_bounded_reflection_without_side_effects(self):
        fake = self._fake({
            "user_intent": "Продолжить разработку VERSAL.",
            "goal_alignment": "Соответствует текущей цели.",
            "tone": "encouraging",
            "confidence": "high",
            "uncertainties": ["Нужно проверить live API."],
            "clarifying_question": "",
            "suggestions": ["Проверить тесты", "Сверить API", "Сохранить решение", "Лишний пункт"],
            "reason": "Есть незавершённый проект.",
        })
        with patch.object(proactive_dialogue, "client", fake), patch.object(
            proactive_dialogue, "build_companion_context", return_value="verified task context"
        ) as context_builder, patch.object(
            proactive_dialogue, "_owner_signals", return_value=(["steps"], [{"title": "VERSAL"}])
        ):
            result = proactive_dialogue.suggest_next_steps(
                proactive_dialogue.SuggestionsIn(
                    recent_dialogue="Нужно улучшить проект VERSAL.",
                    current_goal="Продолжить проект",
                    session_id="signed-session",
                ),
                principal={"type": "user", "user_id": "owner-1"},
            )
        self.assertEqual(len(result["suggestions"]), 3)
        self.assertEqual(result["tone"], "encouraging")
        self.assertEqual(result["confidence"], "high")
        self.assertTrue(result["context_used"])
        self.assertEqual(result["long_term_goals_used"], 1)
        self.assertEqual(result["adaptation_signals"], ["steps"])
        self.assertFalse(result["auto_executed"])
        self.assertFalse(result["memory_written"])
        context_builder.assert_called_once_with("signed-session", "Продолжить проект")

    def test_context_and_owner_signals_are_passed_to_model(self):
        captured = {}
        def create(**kwargs):
            captured["input"] = kwargs["input"]
            return SimpleNamespace(output_text='{"suggestions":[],"tone":"warm","confidence":"low"}')
        fake = SimpleNamespace(responses=SimpleNamespace(create=create))
        with patch.object(proactive_dialogue, "client", fake), patch.object(
            proactive_dialogue, "build_companion_context", return_value="SESSION_ONLY_CONTEXT"
        ), patch.object(
            proactive_dialogue, "_owner_signals", return_value=(["detailed"], [{"title": "Goal"}])
        ):
            result = proactive_dialogue.suggest_next_steps(
                proactive_dialogue.SuggestionsIn(
                    recent_dialogue="Продолжаем.",
                    session_id="session-a",
                ),
                principal={"type": "user", "user_id": "owner-a"},
            )
        self.assertIn("SESSION_ONLY_CONTEXT", captured["input"])
        self.assertIn('"owner_preferences_from_repeated_feedback": ["detailed"]', captured["input"])
        self.assertIn('"active_long_term_goals"', captured["input"])
        self.assertEqual(result["tone"], "warm")

    def test_model_output_is_sanitized_and_invalid_enums_fall_back(self):
        fake = self._fake({
            "tone": "possessive", "confidence": "certain",
            "suggestions": ["  Действие  ", "действие", 42],
            "uncertainties": ["A", "A", "B", "C", "D"],
            "clarifying_question": " " + ("x" * 500),
        })
        with patch.object(proactive_dialogue, "client", fake), patch.object(
            proactive_dialogue, "build_companion_context", return_value=""
        ), patch.object(proactive_dialogue, "_owner_signals", return_value=([], [])):
            result = proactive_dialogue.suggest_next_steps(
                proactive_dialogue.SuggestionsIn(recent_dialogue="Продолжить работу.", session_id="service-session"),
                principal={"type": "service"},
            )
        self.assertEqual(result["tone"], "calm")
        self.assertEqual(result["confidence"], "low")
        self.assertEqual(result["suggestions"], ["Действие"])
        self.assertEqual(result["uncertainties"], ["A", "B", "C"])
        self.assertEqual(len(result["clarifying_question"]), 400)

    def test_bad_json_returns_502(self):
        fake = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text="not json")))
        with patch.object(proactive_dialogue, "client", fake), patch.object(
            proactive_dialogue, "build_companion_context", return_value=""
        ), patch.object(proactive_dialogue, "_owner_signals", return_value=([], [])):
            with self.assertRaises(HTTPException) as raised:
                proactive_dialogue.suggest_next_steps(
                    proactive_dialogue.SuggestionsIn(recent_dialogue="Продолжаем проект.", session_id="service-session"),
                    principal={"type": "service"},
                )
        self.assertEqual(raised.exception.status_code, 502)

    def test_missing_provider_returns_503(self):
        with patch.object(proactive_dialogue, "client", None):
            with self.assertRaises(HTTPException) as raised:
                proactive_dialogue.suggest_next_steps(
                    proactive_dialogue.SuggestionsIn(
                        recent_dialogue="Продолжаем проект.",
                        session_id="signed-session",
                    ),
                    principal={"type": "service"},
                )
        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
