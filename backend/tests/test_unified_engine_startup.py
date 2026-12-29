import os
import sqlite3
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from backend.app import discovery_engine, universal_skill_genesis


class UnifiedEngineStartupTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patches = [
            patch.object(discovery_engine, "connect", self.connect),
            patch.object(universal_skill_genesis, "connect", self.connect),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def test_engine_schema_initializers_are_idempotent_and_support_full_flow(self):
        discovery_engine.init_discovery_db()
        universal_skill_genesis.init_skill_genesis_db()
        discovery_engine.init_discovery_db()
        universal_skill_genesis.init_skill_genesis_db()

        with self.connect() as db:
            tables = {
                row["name"] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            self.assertTrue({
                "discovery_runs",
                "skill_genesis_proposals",
                "versal_skill_catalog",
            }.issubset(tables))
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_research ("
                "id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, question TEXT NOT NULL, "
                "domain_id TEXT, summary TEXT NOT NULL, sources_json TEXT NOT NULL, "
                "status TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO knowledge_research "
                "(id, session_id, question, domain_id, summary, sources_json, status) "
                "VALUES (1, 'session-a', 'Approved research', NULL, 'Verified summary', '[]', 'approved')"
            )

        discovery = discovery_engine.run_discovery(
            discovery_engine.DiscoveryRunIn(
                session_id="session-a",
                question="Compare two independent evidence sources",
                sources=[
                    discovery_engine.EvidenceSourceIn(
                        title="Source Alpha", url="https://alpha.example/report",
                        excerpt="Evidence excerpt from the first independent source."
                    ),
                    discovery_engine.EvidenceSourceIn(
                        title="Source Beta", url="https://beta.example/study",
                        excerpt="Evidence excerpt from the second independent source."
                    ),
                ],
            )
        )
        self.assertTrue(discovery["run_persisted"])
        self.assertEqual(discovery["status"], "pending_review")
        self.assertEqual(discovery_engine.list_discovery_runs(session_id="session-a", limit=20)["count"], 1)

        proposal = universal_skill_genesis.propose_skill(
            universal_skill_genesis.SkillProposalIn(
                session_id="session-a",
                research_ids=[1],
                goal="Create a repeatable evidence review protocol",
            )
        )
        validation = universal_skill_genesis.validate_skill_proposal(
            proposal["id"], session_id="session-a"
        )
        self.assertTrue(validation["passed"])
        decision = universal_skill_genesis.decide_skill_proposal(
            proposal["id"],
            universal_skill_genesis.SkillDecisionIn(
                session_id="session-a", decision="approve", note="Reviewed in test"
            ),
        )
        self.assertEqual(decision["status"], "approved")
        catalog = universal_skill_genesis.list_skill_catalog(session_id="session-a", limit=50)
        self.assertEqual(catalog["count"], 1)
        self.assertFalse(catalog["items"][0]["runtime_enabled"])
        self.assertFalse(catalog["items"][0]["automatic_routing"])

    def test_application_startup_invokes_both_new_database_initializers(self):
        from backend.app import main

        initializer_names = [
            "init_db", "init_file_library_db", "init_identity_db",
            "init_device_registry_db", "init_learning_db", "init_learning_audit_db",
            "init_brain_db", "init_evolution_db", "init_evolution_engine_db",
            "init_global_evolution_db", "init_evolution_lab_db", "init_knowledge_db",
            "init_horizon_workflows_db", "init_world_model_db", "init_patch_proposals_db",
            "init_memory_evaluation_db", "init_hypermemory_db", "init_training_data_db",
            "init_meta_learning_db", "init_knowledge_auditor_db", "init_mind_forge_db",
            "init_discovery_db", "init_skill_genesis_db", "init_scientific_lab_db",
            "init_workspace_db", "init_profile_intelligence_db", "init_voice_profiles_db",
            "init_consciousness_db",
        ]
        with ExitStack() as stack:
            mocks = {
                name: stack.enter_context(patch.object(main, name))
                for name in initializer_names
            }
            stack.enter_context(patch.object(main, "using_turso", return_value=True))
            main.startup()

        mocks["init_discovery_db"].assert_called_once_with()
        mocks["init_skill_genesis_db"].assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
