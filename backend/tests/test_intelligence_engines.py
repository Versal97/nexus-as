import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from backend.app import discovery_engine, universal_skill_genesis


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
            db.execute("CREATE TABLE knowledge_research (id INTEGER PRIMARY KEY, session_id TEXT, question TEXT, domain_id TEXT, summary TEXT, sources_json TEXT, status TEXT)")
            db.execute("CREATE TABLE mind_forge_items (id INTEGER PRIMARY KEY, session_id TEXT, research_question TEXT, synthesis_json TEXT, status TEXT)")
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT)")
            db.execute("INSERT INTO knowledge_research VALUES (1, 'session-a', 'Research question', NULL, 'Approved evidence summary', '[]', 'approved')")
            db.execute("INSERT INTO knowledge_research VALUES (2, 'session-a', 'Pending question', NULL, 'Unapproved summary', '[]', 'pending')")
            db.execute("INSERT INTO knowledge_research VALUES (3, 'session-b', 'Other session', NULL, 'Private summary', '[]', 'approved')")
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

    def test_discovery_dossier_is_free_evidence_gated_and_persisted(self):
        body = discovery_engine.DiscoveryRunIn(
            session_id="session-a",
            question="How can this hypothesis be tested?",
            sources=[
                discovery_engine.EvidenceSourceIn(title="Source A", url="https://alpha.example/paper",
                                                  excerpt="Evidence excerpt with enough detail for review."),
                discovery_engine.EvidenceSourceIn(title="Source B", url="https://beta.example/report",
                                                  excerpt="Independent evidence excerpt with useful context."),
            ],
        )
        result = discovery_engine.run_discovery(body)
        self.assertTrue(result["run_persisted"])
        self.assertEqual(result["status"], "pending_review")
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["paid_api_required"])
        with self.connect() as db:
            run = db.execute("SELECT session_id, status FROM discovery_runs WHERE id=?",
                             (result["run_id"],)).fetchone()
            item = db.execute("SELECT session_id, status, sources_json FROM knowledge_research WHERE id=?",
                              (result["knowledge_id"],)).fetchone()
        self.assertEqual(run["session_id"], "session-a")
        self.assertEqual(item["session_id"], "session-a")
        self.assertEqual(item["status"], "pending")
        self.assertEqual(len(json.loads(item["sources_json"])), 2)

    def test_discovery_rejects_insufficient_domain_diversity(self):
        body = discovery_engine.DiscoveryRunIn(
            session_id="session-a",
            question="How can this hypothesis be tested?",
            sources=[
                discovery_engine.EvidenceSourceIn(title="Source A", url="https://www.alpha.example/a",
                                                  excerpt="Evidence excerpt with enough detail for review."),
                discovery_engine.EvidenceSourceIn(title="Source A copy", url="https://alpha.example/b",
                                                  excerpt="Another excerpt from the same domain."),
            ],
        )
        with self.assertRaises(HTTPException) as raised:
            discovery_engine.run_discovery(body)
        self.assertEqual(raised.exception.status_code, 422)

    def test_skill_genesis_rejects_unapproved_or_cross_session_sources(self):
        body = universal_skill_genesis.SkillProposalIn(
            session_id="session-a", research_ids=[2], goal="Create a reproducible research skill"
        )
        with self.assertRaises(HTTPException) as raised:
            universal_skill_genesis.propose_skill(body)
        self.assertEqual(raised.exception.status_code, 422)
        body.research_ids = [3]
        with self.assertRaises(HTTPException) as raised:
            universal_skill_genesis.propose_skill(body)
        self.assertEqual(raised.exception.status_code, 422)

    def test_skill_requires_validation_and_explicit_approval_before_catalog(self):
        body = universal_skill_genesis.SkillProposalIn(
            session_id="session-a", research_ids=[1], forge_ids=[1],
            goal="Create a reproducible research validation skill"
        )
        proposal = universal_skill_genesis.propose_skill(body)
        self.assertEqual(proposal["status"], "pending_review")
        self.assertFalse(proposal["runtime_enabled"])
        self.assertEqual(proposal["provider_calls"], 0)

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

    def test_both_engines_are_mounted_as_regular_unified_core_routes(self):
        from backend.app.unified_core import router as unified_router
        paths = {route.path for route in unified_router.routes}
        self.assertIn("/v1/unified-core/discovery/status", paths)
        self.assertIn("/v1/unified-core/discovery/run", paths)
        self.assertIn("/v1/unified-core/skill-genesis/propose", paths)
        self.assertIn("/v1/unified-core/skill-genesis/items/{proposal_id}/decision", paths)

    def test_skill_validator_rejects_missing_governance_boundaries(self):
        invalid = universal_skill_genesis.build_skill_blueprint("A valid goal", ["knowledge:1"], 1)
        invalid["safety_boundaries"] = ["Be careful."]
        result = universal_skill_genesis.validate_skill_artifact(invalid)
        self.assertFalse(result["passed"])
        self.assertIn("human_approval_boundary_missing", result["errors"])
        self.assertIn("no_execution_boundary_missing", result["errors"])


if __name__ == "__main__":
    unittest.main()
