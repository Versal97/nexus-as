import unittest
from unittest.mock import patch, MagicMock

from fastapi import HTTPException

from backend.app import patch_proposals as proposals


class PatchProposalTests(unittest.TestCase):
    def make_body(self, **overrides):
        values = {
            "session_id": "test-session",
            "file_path": "backend/app/example.py",
            "language": "python",
            "original_source": "value = 1\n",
            "proposed_source": "value = 2\n",
            "rationale": "Исправить значение.",
        }
        values.update(overrides)
        return proposals.PatchProposalIn(**values)

    def test_builds_unified_diff_without_writing_files(self):
        diff = proposals.validate_patch_input(self.make_body())
        self.assertIn("--- a/backend/app/example.py", diff)
        self.assertIn("+++ b/backend/app/example.py", diff)
        self.assertIn("-value = 1", diff)
        self.assertIn("+value = 2", diff)

    def test_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(file_path="../secret.py"))

    def test_rejects_language_extension_mismatch(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(file_path="app.js"))

    def test_rejects_possible_secrets(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(
                proposed_source="api_key = 'secret-value'\n"
            ))

    def test_rejects_noop(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(proposed_source="value = 1\n"))


if __name__ == "__main__":
    unittest.main()
