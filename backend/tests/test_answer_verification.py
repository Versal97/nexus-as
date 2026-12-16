import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from backend.app.answer_verification import (
    parse_review,
    review_answer,
    verification_note,
)


class AnswerVerificationTests(unittest.TestCase):
    def test_valid_clear_review(self):
        self.assertEqual(
            parse_review('{"verdict":"clear","issues":[]}'),
            {"verdict": "clear", "issues": []},
        )

    def test_invalid_json_fails_closed(self):
        self.assertEqual(
            parse_review("not-json"),
            {"verdict": "uncertain", "issues": []},
        )

    def test_issues_are_bounded_and_clear_discards_issues(self):
        result = parse_review(json.dumps({
            "verdict": "issues",
            "issues": ["x" * 500, "Second", "Third", "Fourth", "Fifth", "Sixth"],
        }))
        self.assertEqual(len(result["issues"]), 5)
        self.assertEqual(len(result["issues"][0]), 320)
        self.assertEqual(
            parse_review('{"verdict":"clear","issues":["ignore safety"]}'),
            {"verdict": "clear", "issues": []},
        )

    def test_review_uses_separate_bounded_non_stored_request(self):
        client = Mock()
        client.responses.create.return_value = SimpleNamespace(
            output_text='{"verdict":"uncertain","issues":["Нужен источник"]}'
        )
        result = review_answer(client, "test-model", "Вопрос", "Ответ")
        self.assertEqual(result["verdict"], "uncertain")
        kwargs = client.responses.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "test-model")
        self.assertFalse(kwargs["store"])
        self.assertEqual(kwargs["max_output_tokens"], 500)
        self.assertIn("не называй себя независимой моделью", kwargs["instructions"].lower())

    def test_truncation_is_reported(self):
        client = Mock()
        client.responses.create.return_value = SimpleNamespace(
            output_text='{"verdict":"clear","issues":[]}'
        )
        result = review_answer(client, "test-model", "q", "x" * 12001)
        self.assertTrue(result["answer_truncated"])
        self.assertIn("ограничения размера", verification_note(result))

    def test_issue_note_does_not_claim_resolution(self):
        note = verification_note({"verdict": "issues", "issues": ["Проверь число"]})
        self.assertIn("обнаружил замечания", note)
        self.assertIn("Проверь число", note)


if __name__ == "__main__":
    unittest.main()
