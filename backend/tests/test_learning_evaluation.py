import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import learning_evaluation as audit


class LearningEvaluationTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(audit, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL)"
            )
        audit.init_learning_audit_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def valid_report(self):
        return {
            "scores": {key: 80 for key in audit.SCORE_KEYS},
            "strengths": ["Отвечает по существу"],
            "improvements": ["Яснее обозначать неопределённость"],
            "summary": "Хороший результат с возможностями улучшения.",
        }

    def test_parser_accepts_only_bounded_report(self):
        parsed = audit.parse_evaluation(json.dumps(self.valid_report(), ensure_ascii=False))
        self.assertEqual(parsed["scores"]["clarity"], 80)
        self.assertEqual(len(parsed["improvements"]), 1)

    def test_parser_rejects_invalid_scores_and_extra_text(self):
        bad = self.valid_report()
        bad["scores"]["clarity"] = 101
        with self.assertRaises(ValueError):
            audit.parse_evaluation(json.dumps(bad))
        with self.assertRaises(ValueError):
            audit.parse_evaluation(json.dumps(self.valid_report()) + " trailing")

    def test_evaluation_persists_report_without_changing_memory(self):
        with self.connect() as db:
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT)")
            db.executemany(
                "INSERT INTO chat_messages(session_id, role, content) VALUES (?, ?, ?)",
                [("s1", "user", "Помоги с задачей"), ("s1", "assistant", "Вот решение")],
            )
        fake_client = SimpleNamespace(responses=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                output_text=json.dumps(self.valid_report(), ensure_ascii=False)
            )
        ))
        with patch.object(audit, "client", fake_client):
            result = audit.evaluate_recent_dialogue(audit.EvaluationIn(session_id="s1"))
        self.assertTrue(result["created"])
        self.assertEqual(result["overall_score"], 80)
        with self.connect() as db:
            saved = db.execute(
                "SELECT overall_score FROM learning_evaluations WHERE session_id = ?", ("s1",)
            ).fetchone()
            self.assertEqual(saved["overall_score"], 80)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_evaluation_requires_enough_dialogue(self):
        with patch.object(audit, "client", object()):
            result = audit.evaluate_recent_dialogue(audit.EvaluationIn(session_id="empty"))
        self.assertFalse(result["created"])


if __name__ == "__main__":
    unittest.main()
