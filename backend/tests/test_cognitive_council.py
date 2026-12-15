import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException

from backend.app import cognitive_council as council


def response(payload):
    return SimpleNamespace(output_text=json.dumps(payload, ensure_ascii=False))


class CognitiveCouncilTests(unittest.TestCase):
    def setUp(self):
        self.body = council.CouncilIn(
            question="Как улучшить качество диалога?",
            context="VERSAL AI",
            evidence=["История диалога сохраняется."],
        )

    @patch.object(council, "client")
    def test_runs_three_perspectives_and_a_synthesis(self, mock_client):
        mock_client.responses.create.side_effect = [
            response({"summary": "Разбор", "findings": ["Контекст важен"], "risks": [], "unknowns": []}),
            response({"summary": "Критика", "findings": [], "risks": ["Слишком длинные ответы"], "unknowns": []}),
            response({"summary": "Проверка", "findings": [], "risks": [], "unknowns": ["Нет внешних источников"]}),
            response({
                "answer": "Улучшить отбор контекста.",
                "caveats": ["Нужны дополнительные тесты."],
                "next_steps": ["Создать eval-набор."],
                "decision": "needs_external_verification",
            }),
        ]
        result = council.run_council(self.body)
        self.assertEqual(mock_client.responses.create.call_count, 4)
        self.assertEqual(result["provider_requests"], 4)
        self.assertEqual(
            [item["role"] for item in result["perspectives"]],
            ["analyst", "skeptic", "verifier"],
        )
        self.assertEqual(result["synthesis"]["decision"], "needs_external_verification")
        self.assertFalse(result["safety"]["external_actions"])

    @patch.object(council, "client", None)
    def test_missing_provider_returns_503(self):
        with self.assertRaises(HTTPException) as raised:
            council.run_council(self.body)
        self.assertEqual(raised.exception.status_code, 503)

    @patch.object(council, "client")
    def test_invalid_role_json_returns_502(self, mock_client):
        mock_client.responses.create.return_value = SimpleNamespace(output_text="not json")
        with self.assertRaises(HTTPException) as raised:
            council.run_council(self.body)
        self.assertEqual(raised.exception.status_code, 502)

    @patch.object(council, "client")
    def test_invalid_synthesis_decision_is_downgraded(self, mock_client):
        mock_client.responses.create.side_effect = [
            response({"summary": "A", "findings": [], "risks": [], "unknowns": []}),
            response({"summary": "B", "findings": [], "risks": [], "unknowns": []}),
            response({"summary": "C", "findings": [], "risks": [], "unknowns": []}),
            response({"answer": "Ответ", "decision": "auto_execute"}),
        ]
        result = council.run_council(self.body)
        self.assertEqual(result["synthesis"]["decision"], "needs_more_information")
        self.assertEqual(result["synthesis"]["answer"], "Ответ")

    def test_input_limits_are_enforced(self):
        with self.assertRaises(Exception):
            council.CouncilIn(question="x" * 12001)


if __name__ == "__main__":
    unittest.main()
