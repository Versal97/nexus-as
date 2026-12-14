import json
import unittest
from unittest.mock import patch

from backend.app import ci_evidence


class CIEvidenceTests(unittest.TestCase):
    def response(self, payload):
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return json.dumps(payload).encode("utf-8")
        return FakeResponse()

    @patch.object(ci_evidence.urllib.request, "urlopen")
    def test_returns_latest_and_last_successful_run(self, urlopen):
        urlopen.return_value = self.response({"workflow_runs": [
            {"name": "VERSAL AI checks", "head_branch": "main", "id": 2,
             "status": "completed", "conclusion": "failure", "created_at": "2026-12-14T12:00:00Z",
             "updated_at": "2026-12-14T12:01:00Z", "html_url": "https://github.com/x/y/actions/runs/2"},
            {"name": "VERSAL AI checks", "head_branch": "main", "id": 1,
             "status": "completed", "conclusion": "success", "created_at": "2026-12-13T12:00:00Z",
             "updated_at": "2026-12-13T12:01:00Z", "html_url": "https://github.com/x/y/actions/runs/1"},
            {"name": "Other workflow", "head_branch": "main", "id": 3,
             "status": "completed", "conclusion": "success"},
        ]})
        result = ci_evidence.fetch_ci_status()
        self.assertEqual(result["state"], "available")
        self.assertEqual(result["latest_run"]["conclusion"], "failure")
        self.assertEqual(result["last_successful_run"]["id"], 1)

    @patch.object(ci_evidence.urllib.request, "urlopen", side_effect=OSError("offline"))
    def test_network_failure_never_claims_success(self, _urlopen):
        result = ci_evidence.fetch_ci_status()
        self.assertEqual(result["state"], "unavailable")
        self.assertIsNone(result["last_successful_run"])
