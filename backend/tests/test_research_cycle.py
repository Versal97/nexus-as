import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import mind_forge
from backend.app.research_cycle import run_research_cycle

SYNTHESIS = {
    "core_principles": ["Principle with a test."],
    "cross_domain_connections": ["Connection with evidence."],
    "new_hypotheses": ["Falsifiable hypothesis."],
    "reasoning_methods": ["A repeatable method."],
    "algorithm_designs": ["Algorithm with baseline."],
    "experiments": ["Dataset, metric and success threshold."],
    "limitations": ["Known limitation."],
    "confidence": {"level": "low", "reason": "Needs independent testing."},
}
CRITIQUE = {
    "verdict": "weak", "score": 40,
    "unsupported_claims": [], "counterexamples": [],
    "missing_evidence": ["Independent dataset."],
    "experiment_quality": ["Fix the baseline."],
    "recommended_revisions": ["Add a control group."],
    "summary": "Promising only as an unverified proposal.",
}


class FakeResponse:
    def __init__(self, value):
        self.output_text = json.dumps(value)


class SequencedClient:
    def __init__(self, *values):
        self.responses = self
        self.values = list(values)

    def create(self, **kwargs):
        if not self.values:
            raise AssertionError("Unexpected provider call")
        return FakeResponse(self.values.pop(0))


class ResearchCycleTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.connect_patch = patch.object(mind_forge, "connect", self.connect)
        self.connect_patch.start()
        with self.connect() as db:
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT)")
            db.execute(
                "CREATE TABLE knowledge_research (id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, "
                "question TEXT NOT NULL, summary TEXT NOT NULL, sources_json TEXT NOT NULL, status TEXT NOT NULL)"
            )
            sources = json.dumps([
                {"title": "Source A", "domain": "a.example", "url": "https://a.example/paper"},
                {"title": "Source B", "domain": "b.example", "url": "https://b.example/paper"},
            ])
            db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES ('session-a', 'Approved research question', 'Approved evidence summary', ?, 'approved')",
                (sources,),
            )
            db.execute(
                "INSERT INTO knowledge_research(session_id, question, summary, sources_json, status) "
                "VALUES ('session-b', 'Other session research', 'Private summary', ?, 'approved')",
                (sources,),
            )
        mind_forge.init_mind_forge_db()

    def tearDown(self):
        self.connect_patch.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def request(self, ids=None):
        return mind_forge.KnowledgeForgeIn(
            session_id="session-a",
            research_ids=ids or [1],
            research_question="How can this method be tested?",
            objective="Produce a falsifiable method and experiment.",
        )

    def test_cycle_synthesizes_and_critiques_without_approval(self):
        fake = SequencedClient(SYNTHESIS, CRITIQUE)
        with patch.object(mind_forge, "client", fake):
            result = run_research_cycle(self.request())
        self.assertEqual(result["status"], "pending_review")
        self.assertEqual(result["critique"]["score"], 40)
        self.assertTrue(result["approval_required"])
        self.assertFalse(result["added_to_memory"])
        self.assertFalse(result["code_executed"])
        with self.connect() as db:
            row = db.execute("SELECT status, critique_json FROM mind_forge_items").fetchone()
            self.assertEqual(row["status"], "pending")
            self.assertIsNotNone(row["critique_json"])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)

    def test_cycle_rejects_unapproved_or_cross_session_research_before_provider_call(self):
        fake = SequencedClient(SYNTHESIS, CRITIQUE)
        with patch.object(mind_forge, "client", fake):
            with self.assertRaises(HTTPException) as raised:
                run_research_cycle(self.request([2]))
        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(len(fake.values), 2)

    def test_critique_failure_preserves_pending_synthesis_for_retry(self):
        fake = SequencedClient(SYNTHESIS)
        with patch.object(mind_forge, "client", fake):
            result = run_research_cycle(self.request())
        self.assertEqual(result["status"], "synthesis_pending_critique_failed")
        self.assertTrue(result["retry_critique"])
        with self.connect() as db:
            row = db.execute("SELECT status, critique_json FROM mind_forge_items").fetchone()
            self.assertEqual(row["status"], "pending")
            self.assertIsNone(row["critique_json"])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memories").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
