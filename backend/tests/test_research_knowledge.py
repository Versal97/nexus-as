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


    def test_autonomous_research_plans_bounded_questions_and_saves_pending_only(self):
        plan = {
            "subquestions": [
                {"question": "Какие исходные данные подтверждают гипотезу?", "purpose": "Проверка данных", "evidence_target": "Первичные наборы данных"},
                {"question": "Какие независимые исследования опровергают гипотезу?", "purpose": "Поиск контрпримеров", "evidence_target": "Репликации и отрицательные результаты"},
                {"question": "Какие практические применения существуют?", "purpose": "Проверка применимости", "evidence_target": "Контролируемые испытания"},
                {"question": "Лишний вопрос, который не должен выполняться?", "purpose": "Лимит", "evidence_target": "Не используется"},
            ]
        }
        responses = [
            FakeResponse("```json\n" + json.dumps(plan) + "\n```", []),
            FakeResponse("Подтверждающая сводка.", ["https://one.example/a", "https://two.example/b"]),
            FakeResponse("Контрпримерная сводка.", ["https://three.example/a", "https://four.example/b"]),
        ]

        class SequenceClient:
            def __init__(self, values):
                self.responses = self
                self.values = list(values)
                self.calls = []
            def create(self, **kwargs):
                self.calls.append(kwargs)
                if not self.values:
                    raise AssertionError("Unexpected provider call")
                return self.values.pop(0)

        fake = SequenceClient(responses)
        with patch.object(knowledge, "client", fake):
            result = knowledge.autonomous_research(
                knowledge.AutonomousResearchIn(
                    session_id="session-a",
                    question="Исследуй проверяемость этой научной гипотезы",
                    max_subquestions=2,
                )
            )
        self.assertEqual(result["planned_count"], 2)
        self.assertEqual(result["saved_pending_count"], 2)
        self.assertTrue(result["approval_required"])
        self.assertFalse(result["automatic_approval"])
        self.assertFalse(result["memory_writes"])
        self.assertEqual(len(fake.calls), 3)
        with self.connect() as db:
            rows = db.execute("SELECT status, session_id FROM knowledge_research ORDER BY id").fetchall()
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row["status"] == "pending" for row in rows))
            self.assertTrue(all(row["session_id"] == "session-a" for row in rows))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_autonomous_research_rejects_duplicate_or_insufficient_plan(self):
        plan = {"subquestions": [
            {"question": "Один и тот же вопрос для проверки", "purpose": "A", "evidence_target": "A"},
            {"question": "Один и тот же вопрос для проверки", "purpose": "B", "evidence_target": "B"},
        ]}
        class PlannerClient:
            def __init__(self):
                self.responses = self
            def create(self, **kwargs):
                return FakeResponse(json.dumps(plan), [])
        with patch.object(knowledge, "client", PlannerClient()):
            with self.assertRaises(HTTPException) as raised:
                knowledge.autonomous_research(
                    knowledge.AutonomousResearchIn(question="Проверь этот научный вопрос подробно")
                )
        self.assertEqual(raised.exception.status_code, 502)
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM knowledge_research").fetchone()[0], 0)


    def test_autonomous_research_keeps_success_when_one_subresearch_fails(self):
        plan = {"subquestions": [
            {"question": "Какие наблюдения поддерживают гипотезу?", "purpose": "Проверка", "evidence_target": "Данные"},
            {"question": "Какие наблюдения противоречат гипотезе?", "purpose": "Опровержение", "evidence_target": "Контрпримеры"},
        ]}
        class SequenceClient:
            def __init__(self):
                self.responses = self
                self.calls = 0
            def create(self, **kwargs):
                self.calls += 1
                if self.calls == 1:
                    return FakeResponse(json.dumps(plan), [])
                if self.calls == 2:
                    return FakeResponse("Есть независимые источники.", ["https://a.example/x", "https://b.example/y"])
                raise RuntimeError("provider temporarily unavailable")

        fake = SequenceClient()
        with patch.object(knowledge, "client", fake):
            result = knowledge.autonomous_research(
                knowledge.AutonomousResearchIn(
                    session_id="session-a",
                    question="Исследуй проверяемость этой гипотезы подробно",
                    max_subquestions=2,
                )
            )
        self.assertEqual(result["status"], "pending_review")
        self.assertEqual(result["saved_pending_count"], 1)
        self.assertEqual(result["research_failed_count"], 1)
        self.assertFalse(result["memory_writes"])
        with self.connect() as db:
            rows = db.execute("SELECT status FROM knowledge_research").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["status"], "pending")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)


    def test_corrupt_citation_json_is_visible_and_cannot_be_approved(self):
        with self.connect() as db:
            item_id = db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES (?, ?, ?, ?, 'pending')",
                ("session-a", "Повреждённая запись", "Сводка", '{"unexpected":"object"}'),
            ).lastrowid

        listed = knowledge.list_knowledge_items(session_id="session-a", status="all", limit=30, domain_id=None)
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["items"][0]["sources"], [])
        self.assertTrue(listed["items"][0]["data_integrity_warning"])

        with self.assertRaises(HTTPException) as raised:
            knowledge.decide_knowledge_item(
                item_id,
                knowledge.KnowledgeDecisionIn(session_id="session-a", decision="approve"),
            )
        self.assertEqual(raised.exception.status_code, 409)
        with self.connect() as db:
            status = db.execute(
                "SELECT status FROM knowledge_research WHERE id=?", (item_id,)
            ).fetchone()["status"]
            self.assertEqual(status, "pending")



    def test_stored_citation_domain_must_match_url_host(self):
        item_id = None
        sources = [
            {"title": "Source A", "domain": "same.example", "url": "https://same.example/a"},
            {"title": "Source B", "domain": "other.example", "url": "https://same.example/b"},
        ]
        with self.connect() as db:
            item_id = db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES (?, ?, ?, ?, 'pending')",
                ("session-a", "Проверка соответствия доменов", "Сводка", json.dumps(sources),),
            ).lastrowid
        listed = knowledge.list_knowledge_items(
            session_id="session-a", status="all", limit=30, domain_id=None
        )
        item = next(value for value in listed["items"] if value["id"] == item_id)
        self.assertTrue(item["data_integrity_warning"])
        with self.assertRaises(HTTPException) as raised:
            knowledge.decide_knowledge_item(
                item_id,
                knowledge.KnowledgeDecisionIn(session_id="session-a", decision="approve"),
            )
        self.assertEqual(raised.exception.status_code, 409)



    def test_malformed_url_citation_does_not_abort_other_citations(self):
        response = FakeResponse(
            "Summary",
            ["https://[malformed", "https://good.example/path", "javascript:alert(1)"],
        )
        citations = knowledge.extract_citations(response)
        self.assertEqual(len(citations), 1)
        self.assertEqual(citations[0]["domain"], "good.example")

    def test_malformed_persisted_url_is_reported_as_corrupt(self):
        sources = [
            {"title": "Bad", "domain": "bad.example", "url": "https://[malformed"},
            {"title": "Good A", "domain": "one.example", "url": "https://one.example/a"},
            {"title": "Good B", "domain": "two.example", "url": "https://two.example/b"},
        ]
        decoded, valid = knowledge._decode_sources(json.dumps(sources))
        self.assertFalse(valid)
        self.assertEqual(len(decoded), 2)



if __name__ == "__main__":
    unittest.main()
