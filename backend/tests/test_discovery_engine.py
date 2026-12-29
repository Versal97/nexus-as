import sqlite3
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app.discovery_engine import DiscoveryRunIn, run_discovery


class DiscoveryEngineTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE knowledge_research (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                question TEXT NOT NULL,
                domain_id TEXT,
                summary TEXT NOT NULL,
                sources_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
            );
            CREATE TABLE discovery_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                question TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT NOT NULL
            );
        """)
        patcher = patch("backend.app.discovery_engine.connect", return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.db.close)

    def test_saves_multi_domain_evidence_as_pending_without_providers(self):
        result = run_discovery(DiscoveryRunIn(
            session_id="session-a",
            question="Проверить архитектурные ограничения VERSAL",
            sources=[
                {
                    "title": "VERSAL source",
                    "url": "https://github.com/Versal97/nexus-as/blob/main/backend/app/discovery_engine.py",
                    "excerpt": "Discovery Engine saves supplied evidence as pending and does not browse by itself.",
                },
                {
                    "title": "NIST SSDF",
                    "url": "https://csrc.nist.gov/Projects/ssdf",
                    "excerpt": "NIST SSDF groups practices around preparation, protection, secure production and response.",
                },
            ],
        ))

        self.assertEqual(result["status"], "pending_review")
        self.assertTrue(result["run_persisted"])
        self.assertEqual(result["distinct_domains"], 2)
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["memory_writes"])
        self.assertFalse(result["automatic_approval"])
        row = self.db.execute(
            "SELECT session_id, status FROM knowledge_research WHERE id=?",
            (result["knowledge_id"],),
        ).fetchone()
        self.assertEqual(tuple(row), ("session-a", "pending"))

    def test_rejects_sources_from_only_one_domain_without_writing(self):
        with self.assertRaises(HTTPException) as error:
            run_discovery(DiscoveryRunIn(
                session_id="session-a",
                question="Проверить архитектурные ограничения VERSAL",
                sources=[
                    {
                        "title": "Source one",
                        "url": "https://github.com/Versal97/nexus-as",
                        "excerpt": "First source excerpt with enough characters for validation.",
                    },
                    {
                        "title": "Source two",
                        "url": "https://github.com/Versal97/nexus-as/tree/main",
                        "excerpt": "Second source excerpt with enough characters for validation.",
                    },
                ],
            ))
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM knowledge_research").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM discovery_runs").fetchone()[0], 0)

    def test_cognitive_horizons_exposes_free_research_action(self):
        from pathlib import Path

        script = Path(__file__).resolve().parents[2] / "web" / "cognitive-horizons.js"
        content = script.read_text(encoding="utf-8")
        self.assertIn("id='horizonsWorkflowResearch'", content)
        self.assertIn("/v1/knowledge/discovery/run", content)
        self.assertIn("research.provider_calls!==0", content)

    def test_discovery_route_is_registered_in_fastapi_app(self):
        from backend.app.main import app

        paths = {route.path for route in app.routes}
        self.assertIn("/v1/knowledge/discovery/run", paths)
        self.assertIn("/v1/knowledge/discovery/status", paths)


if __name__ == "__main__":
    unittest.main()
