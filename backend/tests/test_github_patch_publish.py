import base64
import hashlib
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import github_patch_publish as publisher


class FakeDB:
    def __init__(self, row):
        self.row = row
        self.updates = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=()):
        if query.lstrip().startswith("SELECT"):
            return self
        self.updates.append((query, params))
        return self

    def fetchone(self):
        return self.row


class GitHubPatchPublishTests(unittest.TestCase):
    def make_row(self, source="old = 1\n"):
        return {
            "id": "12345678-1234-1234-1234-123456789abc",
            "session_id": "session-a",
            "file_path": "backend/example.py",
            "language": "python",
            "base_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "proposed_sha256": hashlib.sha256(b"new = 2\n").hexdigest(),
            "proposed_source": "new = 2\n",
            "status": "approved",
            "validation_status": "passed",
            "application_branch": "",
            "application_pr_url": "",
        }

    def test_requires_explicit_true_confirmation(self):
        with self.assertRaises(Exception):
            publisher.ApplyPatchIn(session_id="session-a", confirm=False)

    def test_stale_source_stops_before_branch_creation(self):
        row = self.make_row()
        db = FakeDB(row)
        live = "changed = True\n"
        github_calls = [{
            "type": "file",
            "encoding": "base64",
            "content": base64.b64encode(live.encode()).decode(),
            "sha": "blob-sha",
        }]
        with patch.object(publisher, "VERSAL_GITHUB_TOKEN", "test-token"), \
             patch.object(publisher, "VERSAL_GITHUB_REPOSITORY", "Versal97/nexus-as"), \
             patch.object(publisher, "connect", return_value=db), \
             patch.object(publisher, "github_request", side_effect=github_calls) as request:
            with self.assertRaises(HTTPException) as error:
                publisher.apply_approved_patch(
                    row["id"], publisher.ApplyPatchIn(session_id="session-a", confirm=True)
                )
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(request.call_count, 1)
        self.assertFalse(db.updates)


    def test_unvalidated_patch_is_blocked_before_github_calls(self):
        row = self.make_row()
        row["validation_status"] = "unvalidated"
        db = FakeDB(row)
        with patch.object(publisher, "VERSAL_GITHUB_TOKEN", "test-token"), \
             patch.object(publisher, "VERSAL_GITHUB_REPOSITORY", "Versal97/nexus-as"), \
             patch.object(publisher, "connect", return_value=db), \
             patch.object(publisher, "github_request") as request:
            with self.assertRaises(HTTPException) as error:
                publisher.apply_approved_patch(
                    row["id"], publisher.ApplyPatchIn(session_id="session-a", confirm=True)
                )
        self.assertEqual(error.exception.status_code, 409)
        request.assert_not_called()

    def test_publishes_only_to_new_branch_and_draft_pr(self):
        row = self.make_row()
        db = FakeDB(row)
        live = "old = 1\n"
        responses = [
            {"type": "file", "encoding": "base64",
             "content": base64.b64encode(live.encode()).decode(), "sha": "blob-sha"},
            {"object": {"sha": "base-commit"}},
            {"ref": "refs/heads/versal/patch-1234567812341234"},
            {"content": {"sha": "new-blob"}},
            {"html_url": "https://github.com/Versal97/nexus-as/pull/999"},
        ]
        with patch.object(publisher, "VERSAL_GITHUB_TOKEN", "test-token"), \
             patch.object(publisher, "VERSAL_GITHUB_REPOSITORY", "Versal97/nexus-as"), \
             patch.object(publisher, "VERSAL_GITHUB_BASE_BRANCH", "main"), \
             patch.object(publisher, "connect", return_value=db), \
             patch.object(publisher, "github_request", side_effect=responses) as request:
            result = publisher.apply_approved_patch(
                row["id"], publisher.ApplyPatchIn(session_id="session-a", confirm=True)
            )
        self.assertEqual(result["status"], "draft_pull_request_created")
        self.assertFalse(result["base_branch_modified"])
        self.assertFalse(result["merge_performed"])
        self.assertEqual(request.call_args_list[2].args[0], "POST")
        self.assertEqual(request.call_args_list[2].args[1], "/repos/Versal97/nexus-as/git/refs")
        self.assertIn("refs/heads/versal/patch-", request.call_args_list[2].args[2]["ref"])
        self.assertEqual(request.call_args_list[3].args[0], "PUT")
        self.assertEqual(request.call_args_list[4].args[0], "POST")
        self.assertTrue(request.call_args_list[4].args[2]["draft"])
        self.assertEqual(len(db.updates), 1)


if __name__ == "__main__":
    unittest.main()
