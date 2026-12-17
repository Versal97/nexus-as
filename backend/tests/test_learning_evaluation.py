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
            db.execute(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT)"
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
            "improvements": ["Точнее обозначать неопределённость"],
            "summary": "Есть сильные стороны и конкретные возможности улучшения.",
        }

    def test_parser_accepts_bounded_report(self):
        parsed = audit.parse_evaluation(json.dumps(self.valid_report(), ensure_ascii=False))
        self.assertEqual(parsed["scores"]["clarity"], 80)
        self.assertEqual(len(parsed["improvements"]), 1)

    def test_parser_redacts_sensitive_data_from_model_generated_report(self):
        report = self.valid_report()
        report["strengths"] = ["Контакт: person@example.com"]
        report["improvements"] = ["Bearer abcdefghijklmnopqrstuvwxyz"]
        report["summary"] = "Email person@example.com; пароль: topsecret123"
        parsed = audit.parse_evaluation(json.dumps(report, ensure_ascii=False))
        serialized = json.dumps(parsed, ensure_ascii=False)
        self.assertNotIn("person@example.com", serialized)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz", serialized)
        self.assertNotIn("topsecret123", serialized)
        self.assertIn("[REDACTED]", serialized)

    def test_parser_rejects_bad_scores_extra_fields_and_trailing_text(self):
        bad = self.valid_report()
        bad["scores"]["clarity"] = True
        with self.assertRaises(ValueError):
            audit.parse_evaluation(json.dumps(bad))
        extra = self.valid_report()
        extra["unexpected"] = "value"
        with self.assertRaises(ValueError):
            audit.parse_evaluation(json.dumps(extra))
        with self.assertRaises(ValueError):
            audit.parse_evaluation(json.dumps(self.valid_report()) + " trailing")

    def test_evaluation_is_session_scoped_and_redacts_before_provider(self):
        with self.connect() as db:
            db.executemany(
                "INSERT INTO chat_messages(session_id, role, content) VALUES (?, ?, ?)",
                [
                    ("s1", "user", "Помоги. Email: person@example.com"),
                    ("s1", "assistant", "Вот решение. Bearer abcdefghijklmnopqrstuvwxyz"),
                    ("s2", "user", "Чужой секрет: not-for-this-session"),
                ],
            )
            db.execute(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                ("s1", "Память не должна измениться"),
            )

        captured = {}
        def fake_create(**kwargs):
            captured["input"] = kwargs["input"]
            return SimpleNamespace(
                output_text=json.dumps(self.valid_report(), ensure_ascii=False)
            )
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=fake_create))
        with patch.object(audit, "client", fake_client):
            result = audit.evaluate_recent_dialogue(audit.EvaluationIn(session_id="s1"))

        self.assertTrue(result["created"])
        self.assertEqual(result["overall_score"], 80)
        self.assertNotIn("person@example.com", captured["input"])
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz", captured["input"])
        self.assertNotIn("not-for-this-session", captured["input"])
        self.assertIn("[REDACTED]", captured["input"])
        self.assertFalse(result["transcript_persisted"])
        self.assertFalse(result["memory_changed"])
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 1)
            saved = db.execute(
                "SELECT overall_score FROM learning_evaluations WHERE session_id = ?",
                ("s1",),
            ).fetchone()
            self.assertEqual(saved["overall_score"], 80)

    def test_transcript_redacts_before_per_message_truncation(self):
        secret = "Bearer " + ("x" * 40)
        content = ("safe " * 275) + secret
        transcript = audit._build_redacted_transcript([
            {"role": "user", "content": content},
        ])
        self.assertNotIn("x" * 40, transcript)
        self.assertIn("[REDACTED]", transcript)

    def test_evaluation_requires_enough_dialogue(self):
        with patch.object(audit, "client", object()):
            result = audit.evaluate_recent_dialogue(audit.EvaluationIn(session_id="empty"))
        self.assertFalse(result["created"])

    def test_provider_failure_does_not_store_a_report(self):
        with self.connect() as db:
            db.executemany(
                "INSERT INTO chat_messages(session_id, role, content) VALUES (?, ?, ?)",
                [("s1", "user", "Вопрос"), ("s1", "assistant", "Ответ")],
            )
        fake_client = SimpleNamespace(
            responses=SimpleNamespace(create=lambda **kwargs: (_ for _ in ()).throw(RuntimeError("provider down")))
        )
        with patch.object(audit, "client", fake_client):
            with self.assertRaises(HTTPException) as raised:
                audit.evaluate_recent_dialogue(audit.EvaluationIn(session_id="s1"))
        self.assertEqual(raised.exception.status_code, 502)
        with self.connect() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM learning_evaluations").fetchone()[0], 0
            )


if __name__ == "__main__":
    unittest.main()
