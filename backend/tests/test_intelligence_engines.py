import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import discovery_engine, universal_skill_genesis


SKILL = {
    "name": "Проверка исследовательских гипотез",
    "summary": "Пошаговая проверка новых гипотез по источникам и тестам.",
    "purpose": "Помогать превращать подтверждённые исследования в воспроизводимый протокол.",
    "triggers": ["Появилась новая проверяемая гипотеза.", "Нужно сравнить несколько источников."],
    "inputs": ["Одобренные материалы с источниками."],
    "procedure": ["Сформулировать гипотезу.", "Определить критерии опровержения.", "Сопоставить результаты с baseline."],
    "safety_boundaries": ["Внешние действия требуют human approval.", "Never execute generated code."],
    "success_criteria": ["Все выводы связаны с источниками.", "Тесты воспроизводимы."],
    "evaluation_tests": ["Проверка на контрольном наборе.", "Проверка на противоречивых источниках."],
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


class IntelligenceEnginesTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patches = [
            patch.object(discovery_engine, "connect", self.connect),
            patch.object(universal_skill_genesis, "connect", self.connect),
        ]
        for item in self.patches:
            item.start()
        with self.connect() as db:
            db.execute("CREATE TABLE knowledge_research (id INTEGER PRIMARY KEY, session_id TEXT, question TEXT, summary TEXT, sources_json TEXT, status TEXT)")
            db.execute("CREATE TABLE mind_forge_items (id INTEGER PRIMARY KEY, session_id TEXT, research_question TEXT, synthesis_json TEXT, status TEXT)")
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT)")
            db.execute("INSERT INTO knowledge_research VALUES (1, 'session-a', 'Research question', 'Approved evidence summary', '[]', 'approved')")
            db.execute("INSERT INTO knowledge_research VALUES (2, 'session-a', 'Pending question', 'Unapproved summary', '[]', 'pending')")
            db.execute("INSERT INTO knowledge_research VALUES (3, 'session-b', 'Other session', 'Private summary', '[]', 'approved')")
            db.execute("INSERT INTO mind_forge_items VALUES (1, 'session-a', 'Forge question', '{}', 'approved')")
        discovery_engine.init_discovery_db()
        universal_skill_genesis.init_skill_genesis_db()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def test_discovery_run_is_persisted_with_session_scope(self):
        fake_result = {"status": "pending_review", "planned_count": 2, "saved_pending_count": 1,
                       "approval_required": True, "memory_writes": False}
        body = discovery_engine.DiscoveryRunIn(session_id="session-a", question="How can this hypothesis be tested?")
        with patch.object(discovery_engine, "autonomous_research", return_value=fake_result):
            result = discovery_engine.run_discovery(body)
        self.assertTrue(result["run_persisted"])
        self.assertEqual(result["status"], "pending_review")
        with self.connect() as db:
            row = db.execute("SELECT session_id, status, result_json FROM discovery_runs WHERE id=?",
                             (result["run_id"],)).fetchone()
        self.assertEqual(row["session_id"], "session-a")
        self.assertEqual(json.loads(row["result_json"])["saved_pending_count"], 1)

    def test_skill_genesis_rejects_unapproved_or_cross_session_sources(self):
        body = universal_skill_genesis.SkillProposalIn(
            session_id="session-a", research_ids=[2], goal="Create a reproducible research skill"
        )
        with patch.object(universal_skill_genesis, "client", FakeClient(SKILL)):
            with self.assertRaises(HTTPException) as raised:
                universal_skill_genesis.propose_skill(body)
        self.assertEqual(raised.exception.status_code, 422)
        body.research_ids = [3]
        with patch.object(universal_skill_genesis, "client", FakeClient(SKILL)):
            with self.assertRaises(HTTPException) as raised:
                universal_skill_genesis.propose_skill(body)
        self.assertEqual(raised.exception.status_code, 422)

    def test_skill_requires_validation_and_explicit_approval_before_catalog(self):
        body = universal_skill_genesis.SkillProposalIn(
            session_id="session-a", research_ids=[1], forge_ids=[1],
            goal="Create a reproducible research validation skill"
        )
        fake = FakeClient(SKILL)
        with patch.object(universal_skill_genesis, "client", fake):
            proposal = universal_skill_genesis.propose_skill(body)
        self.assertEqual(proposal["status"], "pending_review")
        self.assertFalse(proposal["runtime_enabled"])
        self.assertEqual(fake.last_args["store"], False)

        with self.assertRaises(HTTPException) as raised:
            universal_skill_genesis.decide_skill_proposal(
                proposal["id"],
                universal_skill_genesis.SkillDecisionIn(session_id="session-a", decision="approve"),
            )
        self.assertEqual(raised.exception.status_code, 409)

        validation = universal_skill_genesis.validate_skill_proposal(proposal["id"], session_id="session-a")
        self.assertTrue(validation["passed"])
        decision = universal_skill_genesis.decide_skill_proposal(
            proposal["id"],
            universal_skill_genesis.SkillDecisionIn(session_id="session-a", decision="approve", note="Reviewed"),
        )
        self.assertEqual(decision["status"], "approved")
        self.assertTrue(decision["added_to_skill_catalog"])
        self.assertFalse(decision["runtime_enabled"])
        with self.connect() as db:
            row = db.execute("SELECT session_id, runtime_enabled, automatic_routing FROM versal_skill_catalog").fetchone()
        self.assertEqual(row["session_id"], "session-a")
        self.assertEqual(row["runtime_enabled"], 0)
        self.assertEqual(row["automatic_routing"], 0)

    def test_skill_validator_rejects_missing_governance_boundaries(self):
        invalid = dict(SKILL)
        invalid["safety_boundaries"] = ["Be careful."]
        result = universal_skill_genesis.validate_skill_artifact(invalid)
        self.assertFalse(result["passed"])
        self.assertIn("human_approval_boundary_missing", result["errors"])
        self.assertIn("no_execution_boundary_missing", result["errors"])


if __name__ == "__main__":
    unittest.main()
