import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import mind_forge


SYNTHESIS = {
    "core_principles": ["Принцип с обоснованием."],
    "cross_domain_connections": ["Связь с критерием проверки."],
    "new_hypotheses": ["Гипотеза, которую можно опровергнуть."],
    "reasoning_methods": ["Метод с пошаговым описанием."],
    "algorithm_designs": ["Алгоритм с baseline и метрикой."],
    "experiments": ["Тестовые данные и критерий успеха."],
    "limitations": ["Ограничение метода."],
    "confidence": {"level": "low", "reason": "Требуются эксперименты."},
}
CRITIQUE = {
    "verdict": "weak",
    "score": 42,
    "unsupported_claims": ["Недостаточно данных."],
    "counterexamples": ["Возможен альтернативный сценарий."],
    "missing_evidence": ["Нужна независимая выборка."],
    "experiment_quality": ["Baseline следует зафиксировать заранее."],
    "recommended_revisions": ["Добавить контрольную группу."],
    "summary": "Предложение требует доработки.",
}


class FakeResponse:
    def __init__(self, value):
        self.output_text = json.dumps(value, ensure_ascii=False)


class FakeClient:
    def __init__(self, value):
        self.responses = self
        self.value = value
        self.last_args = None

    def create(self, **kwargs):
        self.last_args = kwargs
        return FakeResponse(self.value)


class MindForgeTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(mind_forge, "connect", self.connect)
        self.patch_connect.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, content TEXT NOT NULL, "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
            )
            db.execute(
                "CREATE TABLE knowledge_research ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, "
                "question TEXT NOT NULL, summary TEXT NOT NULL, "
                "sources_json TEXT NOT NULL, status TEXT NOT NULL)"
            )
        mind_forge.init_mind_forge_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def make_forge_input(self, session_id="session-a"):
        return mind_forge.ForgeIn(
            session_id=session_id,
            research_question="Как проверить новый метод рассуждения?",
            materials=[
                mind_forge.MaterialIn(
                    title="Исследовательская заметка",
                    kind="research",
                    content="Достаточно длинное содержание для тестового материала.",
                )
            ],
        )

    def create_pending_item(self, session_id="session-a"):
        fake = FakeClient(SYNTHESIS)
        with patch.object(mind_forge, "client", fake):
            result = mind_forge.synthesize(self.make_forge_input(session_id))
        return result["item_id"], fake

    def test_synthesis_stays_pending_until_explicit_session_approval(self):
        item_id, fake = self.create_pending_item()
        self.assertEqual(fake.last_args["store"], False)
        with self.connect() as db:
            self.assertEqual(
                db.execute("SELECT status FROM mind_forge_items WHERE id=?", (item_id,)).fetchone()["status"],
                "pending",
            )
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

        with self.assertRaises(HTTPException) as raised:
            mind_forge.decide_mind_forge_item(
                item_id,
                mind_forge.DecisionIn(session_id="session-b", decision="approve"),
            )
        self.assertEqual(raised.exception.status_code, 404)

        decision = mind_forge.decide_mind_forge_item(
            item_id,
            mind_forge.DecisionIn(session_id="session-a", decision="approve", note="Проверено"),
        )
        self.assertEqual(decision["status"], "approved")
        with self.connect() as db:
            memory = db.execute("SELECT session_id, content FROM memories").fetchone()
            self.assertEqual(memory["session_id"], "session-a")
            self.assertIn("core_principles", memory["content"])

        with self.assertRaises(HTTPException) as raised:
            mind_forge.decide_mind_forge_item(
                item_id,
                mind_forge.DecisionIn(session_id="session-a", decision="approve"),
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_adversarial_critique_does_not_approve_or_add_memory(self):
        item_id, _ = self.create_pending_item()
        fake = FakeClient(CRITIQUE)
        with patch.object(mind_forge, "client", fake):
            result = mind_forge.critique_mind_forge_item(item_id, session_id="session-a")
        self.assertEqual(result["status"], "pending_review")
        self.assertFalse(result["approved"])
        self.assertFalse(result["added_to_memory"])
        self.assertEqual(result["critique"]["score"], 42)
        self.assertIn("не являешься независимой моделью", fake.last_args["instructions"])
        self.assertIn("ту же настроенную модель и провайдера", fake.last_args["instructions"])
        with self.connect() as db:
            row = db.execute(
                "SELECT status, critique_json FROM mind_forge_items WHERE id=?", (item_id,)
            ).fetchone()
            self.assertEqual(row["status"], "pending")
            self.assertIsNotNone(row["critique_json"])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_critique_rejects_other_session_and_non_pending_items(self):
        item_id, _ = self.create_pending_item()
        with patch.object(mind_forge, "client", FakeClient(CRITIQUE)):
            with self.assertRaises(HTTPException) as raised:
                mind_forge.critique_mind_forge_item(item_id, session_id="session-b")
        self.assertEqual(raised.exception.status_code, 404)

        mind_forge.decide_mind_forge_item(
            item_id,
            mind_forge.DecisionIn(session_id="session-a", decision="reject"),
        )
        with patch.object(mind_forge, "client", FakeClient(CRITIQUE)):
            with self.assertRaises(HTTPException) as raised:
                mind_forge.critique_mind_forge_item(item_id, session_id="session-a")
        self.assertEqual(raised.exception.status_code, 409)

    def test_from_knowledge_uses_only_approved_records_in_same_session(self):
        sources = [
            {"title": "Источник A", "domain": "a.example", "url": "https://a.example/paper"},
            {"title": "Источник B", "domain": "b.example", "url": "https://b.example/paper"},
        ]
        with self.connect() as db:
            approved_id = db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES (?, ?, ?, ?, 'approved')",
                ("session-a", "Вопрос из исследования", "Проверенная сводка", json.dumps(sources)),
            ).lastrowid
            pending_id = db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES (?, ?, ?, ?, 'pending')",
                ("session-a", "Ожидающий вопрос", "Неодобренная сводка", json.dumps(sources)),
            ).lastrowid
            other_session_id = db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES (?, ?, ?, ?, 'approved')",
                ("session-b", "Чужой вопрос", "Чужая сводка", json.dumps(sources)),
            ).lastrowid

        fake = FakeClient(SYNTHESIS)
        body = mind_forge.KnowledgeForgeIn(
            session_id="session-a",
            research_ids=[approved_id],
            research_question="Какие принципы следуют из одобренных исследований?",
        )
        with patch.object(mind_forge, "client", fake):
            result = mind_forge.synthesize_from_approved_knowledge(body)
        self.assertEqual(result["status"], "pending_review")
        self.assertIn("Проверенная сводка", fake.last_args["input"])
        self.assertIn("https://a.example/paper", fake.last_args["input"])
        self.assertNotIn("Неодобренная сводка", fake.last_args["input"])
        self.assertNotIn("Чужая сводка", fake.last_args["input"])

        for invalid_id in (pending_id, other_session_id):
            invalid = mind_forge.KnowledgeForgeIn(
                session_id="session-a",
                research_ids=[invalid_id],
                research_question="Проверь границы доступа к материалам",
            )
            with self.assertRaises(HTTPException) as raised:
                mind_forge.synthesize_from_approved_knowledge(invalid)
            self.assertEqual(raised.exception.status_code, 422)

    def test_database_migration_adds_critique_columns_to_legacy_table(self):
        with self.connect() as db:
            db.execute("DROP TABLE mind_forge_items")
            db.execute(
                "CREATE TABLE mind_forge_items ("
                "id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, "
                "research_question TEXT NOT NULL, objective TEXT NOT NULL, "
                "materials_json TEXT NOT NULL, synthesis_json TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT 'pending', decision_note TEXT NOT NULL DEFAULT '', "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP, reviewed_at DATETIME)"
            )
        mind_forge.init_mind_forge_db()
        with self.connect() as db:
            columns = {
                row["name"] for row in db.execute("PRAGMA table_info(mind_forge_items)")
            }
        self.assertIn("critique_json", columns)
        self.assertIn("critiqued_at", columns)


    def test_corrupt_persisted_json_is_reported_without_breaking_item_list(self):
        item_id, _ = self.create_pending_item()
        with self.connect() as db:
            db.execute(
                "UPDATE mind_forge_items SET synthesis_json=?, critique_json=? WHERE id=?",
                ("not-json", "{bad-json", item_id),
            )
        result = mind_forge.list_mind_forge_items(session_id="session-a", status="all", limit=20)
        item = next(value for value in result["items"] if value["id"] == item_id)
        self.assertIsNone(item["synthesis"])
        self.assertIsNone(item["critique"])
        self.assertTrue(item["data_integrity_warning"])

    def test_corrupt_materials_stop_critique_with_controlled_conflict(self):
        item_id, _ = self.create_pending_item()
        with self.connect() as db:
            db.execute(
                "UPDATE mind_forge_items SET materials_json=? WHERE id=?",
                ("not-json", item_id),
            )
        fake = FakeClient(CRITIQUE)
        with patch.object(mind_forge, "client", fake):
            with self.assertRaises(HTTPException) as raised:
                mind_forge.critique_mind_forge_item(item_id, session_id="session-a")
        self.assertEqual(raised.exception.status_code, 409)
        self.assertIsNone(fake.last_args)



if __name__ == "__main__":
    unittest.main()
