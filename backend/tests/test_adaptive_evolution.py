import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import evolution_lab as lab


class AdaptiveEvolutionTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(lab, "connect", self.connect)
        self.patch_connect.start()
        lab.init_evolution_engine_db()
        with self.connect() as db:
            db.execute("""
                CREATE TABLE evolution_benchmarks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    suite_version TEXT NOT NULL,
                    results_json TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE learning_evaluations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    scores_json TEXT NOT NULL
                )
            """)

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def add_signals(self, session_id="s1", benchmark_score=0.5, clarity=50):
        results = {
            "baseline": {
                "model": "baseline",
                "results": [{
                    "case": "reasoning",
                    "score": benchmark_score,
                    "checks": {"exact_steps": False, "nonempty": True},
                    "answer": "PRIVATE_SYNTHETIC_ANSWER_MUST_NOT_BE_COPIED",
                }],
            },
            "candidate": {
                "model": "candidate",
                "results": [{
                    "case": "reasoning",
                    "score": 0.75,
                    "checks": {"exact_steps": False},
                    "answer": "PRIVATE_SYNTHETIC_ANSWER_MUST_NOT_BE_COPIED",
                }],
            },
        }
        with self.connect() as db:
            db.execute(
                "INSERT INTO evolution_benchmarks(session_id, suite_version, results_json) VALUES (?, ?, ?)",
                (session_id, "versal-practical-v3", json.dumps(results)),
            )
            db.execute(
                "INSERT INTO learning_evaluations(session_id, scores_json) VALUES (?, ?)",
                (session_id, json.dumps({
                    "clarity": clarity, "relevance": 85, "reasoning": 80,
                    "calibration": 90, "usefulness": 88,
                })),
            )

    def run_cycle(self, session_id="s1"):
        with patch.object(lab, "_evolution_inventory", return_value={
            "session_id": session_id, "chat_messages": 0, "memories": 0,
            "tasks": 0, "learning_proposals_pending": 0, "benchmark_runs": 1,
        }):
            return lab.run_evolution_cycle(lab.EvolutionCycleIn(session_id=session_id))

    def test_cycle_turns_weak_benchmark_and_dialogue_scores_into_targeted_proposals(self):
        self.add_signals()
        result = self.run_cycle()
        self.assertTrue(result["created_count"] >= 7)
        self.assertEqual(
            result["adaptive_feedback_sources"],
            ["benchmark_scores", "dialogue_quality_scores"],
        )
        self.assertFalse(result["private_message_content_read"])
        with self.connect() as db:
            rows = db.execute(
                "SELECT proposal_key, title, problem, proposal FROM evolution_engine_proposals WHERE session_id='s1'"
            ).fetchall()
        proposals = [dict(row) for row in rows]
        benchmark = [row for row in proposals if row["proposal_key"].startswith("benchmark-gap:")]
        dialogue = [row for row in proposals if row["proposal_key"].startswith("dialogue-gap:")]
        self.assertEqual(len(benchmark), 1)
        self.assertEqual(len(dialogue), 1)
        combined = json.dumps(proposals, ensure_ascii=False)
        self.assertIn("reasoning", combined)
        self.assertIn("ясность ответов", combined)
        self.assertNotIn("PRIVATE_SYNTHETIC_ANSWER_MUST_NOT_BE_COPIED", combined)

    def test_adaptive_proposals_are_deduplicated_and_session_scoped(self):
        self.add_signals("s1")
        first = self.run_cycle("s1")
        second = self.run_cycle("s1")
        other = self.run_cycle("s2")
        self.assertEqual(len([p for p in first["created_proposals"] if p["key"].startswith(("benchmark-gap:", "dialogue-gap:"))]), 2)
        self.assertEqual(len([p for p in second["created_proposals"] if p["key"].startswith(("benchmark-gap:", "dialogue-gap:"))]), 0)
        self.assertEqual(len([p for p in other["created_proposals"] if p["key"].startswith(("benchmark-gap:", "dialogue-gap:"))]), 0)
        with self.connect() as db:
            s1_count = db.execute(
                "SELECT COUNT(*) FROM evolution_engine_proposals WHERE session_id='s1' AND proposal_key LIKE 'benchmark-gap:%'"
            ).fetchone()[0]
            s2_count = db.execute(
                "SELECT COUNT(*) FROM evolution_engine_proposals WHERE session_id='s2' AND proposal_key LIKE 'benchmark-gap:%'"
            ).fetchone()[0]
        self.assertEqual(s1_count, 1)
        self.assertEqual(s2_count, 0)

    def test_new_score_band_can_create_a_new_versioned_hypothesis(self):
        self.add_signals("s1", benchmark_score=0.5, clarity=50)
        self.run_cycle("s1")
        self.add_signals("s1", benchmark_score=0.25, clarity=30)
        result = self.run_cycle("s1")
        adaptive = [p for p in result["created_proposals"] if p["key"].startswith(("benchmark-gap:", "dialogue-gap:"))]
        self.assertEqual(len(adaptive), 2)
        self.assertTrue(any(":2" in p["key"] for p in adaptive))
        self.assertTrue(any(":3" in p["key"] for p in adaptive))


if __name__ == "__main__":
    unittest.main()
