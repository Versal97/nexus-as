import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import code_review_skill as skill


class CodeReviewSkillTests(unittest.TestCase):
    def test_python_syntax_is_checked_without_execution(self):
        valid = skill.static_check("python", "value = 1")
        invalid = skill.static_check("python", "def broken(:")
        self.assertEqual(valid["status"], "passed")
        self.assertEqual(invalid["status"], "failed")
        self.assertEqual(invalid["line"], 1)

    def test_json_syntax_is_checked(self):
        self.assertEqual(skill.static_check("json", '{"ok": true}')["status"], "passed")
        self.assertEqual(skill.static_check("json", '{"ok": }')["status"], "failed")

    def test_other_languages_are_not_claimed_as_locally_parsed(self):
        result = skill.static_check("javascript", "const value = 1;")
        self.assertEqual(result["status"], "not_run")

    def test_secrets_are_redacted_before_review(self):
        safe, count = skill.redact_secrets("api_key='super-secret-value' and user@example.com")
        self.assertNotIn("super-secret-value", safe)
        self.assertNotIn("user@example.com", safe)
        self.assertGreaterEqual(count, 2)

    def test_review_output_is_bounded_and_normalized(self):
        result = skill.validate_review({
            "summary": " Review ",
            "findings": [{"severity": "unknown", "title": "Issue", "details": "Details", "line": 2}],
            "suggested_patch": "diff --git a/a b/a",
            "tests_to_run": ["python -m unittest"],
        })
        self.assertEqual(result["summary"], "Review")
        self.assertEqual(result["findings"][0]["severity"], "info")
        self.assertEqual(result["findings"][0]["line"], 2)

    def test_invalid_review_shape_is_rejected(self):
        with self.assertRaises(ValueError):
            skill.validate_review(["not", "an", "object"])


if __name__ == "__main__":
    unittest.main()
