import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import research_knowledge as knowledge


class FakeResponse:
    def __init__(self, summary, urls):
        self.output_text = summary
        self._data = {
            "output": [{
                "content": [{
                    "type": "output_text",
                    "annotations": [
                        {"type": "url_citation", "title": "Source " + str(i),
                         "url": url}
                        for i, url in enumerate(urls)
                    ],
                }]
            }]
        }

    def model_dump(self):
        return self._data


class FakeClient:
    def __init__(self, response):
        self.responses = self
        self.response = response
        self.last_args = None

    def create(self, **kwargs):
        self.last_args = kwargs
        return self.response


class KnowledgeResearchTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(knowledge, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, content TEXT NOT NULL, "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
            )
        knowledge.init_knowledge_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def test_research_requires_two_distinct_domains_and_saves_pending(self):
        fake = FakeClient(FakeResponse(
            "Вывод с оговорками.",
            ["https://example.com/a", "https://example.org/b", "https://example.com/c"],
        ))
        with patch.object(knowledge, "client", fake):
            result = knowledge.research_knowledge(
                knowledge.ResearchIn(session_id="session-a", question="Проверь этот вопрос подробно")
            )
        self.assertEqual(result["status"], "pending_review")
        self.assertEqual(result["item"]["distinct_domains"], 2)
        self.assertEqual(len(result["item"]["sources"]), 3)
        self.assertEqual(fake.last_args["tools"], [{"type": "web_search_preview"}])
        with self.connect() as db:
            row = db.execute("SELECT status FROM knowledge_research").fetchone()
            self.assertEqual(row["status"], "pending")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_one_domain_is_not_saved(self):
        fake = FakeClient(FakeResponse(
            "Недостаточно независимых подтверждений.",
            ["https://example.com/a", "https://example.com/b"],
        ))
        with patch.object(knowledge, "client", fake):
            result = knowledge.research_knowledge(
                knowledge.ResearchIn(question="Проверь источники по теме")
            )
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertFalse(result["saved"])
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM knowledge_research").fetchone()[0], 0)

    def test_approval_adds_sourced_summary_only_to_originating_session(self):
        fake = FakeClient(FakeResponse(
            "Краткий подтверждённый вывод.",
            ["https://one.example/source", "https://two.example/source"],
        ))
        with patch.object(knowledge, "client", fake):
            result = knowledge.research_knowledge(
                knowledge.ResearchIn(session_id="session-a", question="Проверь источники и факты")
            )
        item_id = result["item"]["id"]
        decision = knowledge.decide_knowledge_item(
            item_id, knowledge.KnowledgeDecisionIn(session_id="session-a", decision="approve")
        )
        self.assertTrue(decision["added_to_session_memory"])
        with self.connect() as db:
            row = db.execute("SELECT session_id, content FROM memories").fetchone()
            self.assertEqual(row["session_id"], "session-a")
            self.assertIn("Краткий подтверждённый вывод", row["content"])
            self.assertIn("https://one.example/source", row["content"])
            self.assertEqual(
                db.execute("SELECT status FROM knowledge_research WHERE id=?", (item_id,)).fetchone()["status"],
                "approved",
            )

    def test_other_session_cannot_decide_and_decision_is_one_time(self):
        fake = FakeClient(FakeResponse(
            "Сводка.",
            ["https://one.example/source", "https://two.example/source"],
        ))
        with patch.object(knowledge, "client", fake):
            result = knowledge.research_knowledge(
                knowledge.ResearchIn(session_id="session-a", question="Проведи проверку источников")
            )
        item_id = result["item"]["id"]
        with self.assertRaises(HTTPException) as raised:
            knowledge.decide_knowledge_item(
                item_id, knowledge.KnowledgeDecisionIn(session_id="session-b", decision="approve")
            )
        self.assertEqual(raised.exception.status_code, 404)
        knowledge.decide_knowledge_item(
            item_id, knowledge.KnowledgeDecisionIn(session_id="session-a", decision="reject")
        )
        with self.assertRaises(HTTPException) as raised:
            knowledge.decide_knowledge_item(
                item_id, knowledge.KnowledgeDecisionIn(session_id="session-a", decision="approve")
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_domain_tag_is_saved_and_guides_research_prompt(self):
        fake = FakeClient(FakeResponse(
            "Вывод по робототехнике.",
            ["https://one.example/source", "https://two.example/source"],
        ))
        with patch.object(knowledge, "client", fake):
            result = knowledge.research_knowledge(
                knowledge.ResearchIn(
                    session_id="session-a",
                    question="Исследуй современные системы управления роботами",
                    domain_id="robotics",
                )
            )
        self.assertEqual(result["item"]["domain_id"], "robotics")
        self.assertEqual(result["item"]["domain_name"], "Робототехника")
        self.assertIn("Робототехника", fake.last_args["input"])
        with self.connect() as db:
            row = db.execute("SELECT domain_id FROM knowledge_research").fetchone()
            self.assertEqual(row["domain_id"], "robotics")
        listed = knowledge.list_knowledge_items(
            session_id="session-a", status="all", limit=30, domain_id="robotics"
        )
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["items"][0]["domain_id"], "robotics")

    def test_unknown_domain_is_rejected_before_provider_call(self):
        with self.assertRaises(HTTPException) as raised:
            knowledge.research_knowledge(
                knowledge.ResearchIn(
                    question="Проверь этот исследовательский вопрос",
                    domain_id="not-a-real-domain",
                )
            )
        self.assertEqual(raised.exception.status_code, 422)

    def test_unsafe_citation_schemes_are_ignored(self):
        response = FakeResponse("Summary", ["javascript:alert(1)", "https://good.example/path"])
        citations = knowledge.extract_citations(response)
        self.assertEqual(len(citations), 1)
        self.assertEqual(citations[0]["domain"], "good.example")


if __name__ == "__main__":
    unittest.main()
