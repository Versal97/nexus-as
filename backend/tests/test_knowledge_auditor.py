import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

from backend.app import knowledge_auditor as auditor


class KnowledgeAuditorTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(auditor, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE knowledge_research (id INTEGER PRIMARY KEY, session_id TEXT, "
                "question TEXT, summary TEXT, sources_json TEXT, status TEXT)"
            )
            db.execute(
                "INSERT INTO knowledge_research VALUES "
                "(1, 's1', 'Question?', 'Saved summary', '[]', 'approved')"
            )
        auditor.init_knowledge_auditor_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_missing_item_is_session_scoped(self):
        with patch.object(auditor, "client", object()):
            with self.assertRaises(HTTPException) as raised:
                auditor.audit_knowledge_item(1, auditor.AuditIn(session_id="other"))
        self.assertEqual(raised.exception.status_code, 404)

    def test_audit_report_is_separate_from_original_knowledge(self):
        report = {
            "verdict": "partly_supported",
            "summary": "Some details need updating.",
            "findings": [{"claim": "A", "assessment": "uncertain", "explanation": "No current source"}],
            "fresh_sources": [],
            "limitations": ["Insufficient independent evidence"],
        }
        fake_client = Mock()
        fake_client.responses.create.return_value = Mock(output_text=json.dumps(report))
        with patch.object(auditor, "client", fake_client):
            result = auditor.audit_knowledge_item(1, auditor.AuditIn(session_id="s1"))
        self.assertFalse(result["source_memory_changed"])
        self.assertFalse(result["knowledge_item_changed"])
        with self.connect() as db:
            original = db.execute(
                "SELECT status, summary FROM knowledge_research WHERE id=1"
            ).fetchone()
            count = db.execute("SELECT COUNT(*) AS n FROM knowledge_audits").fetchone()["n"]
        self.assertEqual((original["status"], original["summary"]), ("approved", "Saved summary"))
        self.assertEqual(count, 1)

    def test_invalid_audit_json_is_rejected(self):
        fake_client = Mock()
        fake_client.responses.create.return_value = Mock(output_text="not json")
        with patch.object(auditor, "client", fake_client):
            with self.assertRaises(HTTPException) as raised:
                auditor.audit_knowledge_item(1, auditor.AuditIn(session_id="s1"))
        self.assertEqual(raised.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
