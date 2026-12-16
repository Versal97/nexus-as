import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import evolution_lab as lab
from backend.app.evolution_lab import MetaObserverFeedbackIn


class AutonomousEvolutionEngineTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(lab, "connect", self.connect)
        self.patch_connect.start()
        lab.init_evolution_engine_db()
        with self.connect() as db:
            db.execute("CREATE TABLE chat_messages (id INTEGER PRIMARY KEY, session_id TEXT)")
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, session_id TEXT)")
            db.execute("CREATE TABLE agent_tasks (id TEXT PRIMARY KEY, session_id TEXT)")
            db.execute("CREATE TABLE learning_proposals (id INTEGER PRIMARY KEY, session_id TEXT, status TEXT)")
            db.execute("CREATE TABLE evolution_benchmarks (id INTEGER PRIMARY KEY, session_id TEXT)")

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_status_reports_isolated_candidate_lab_without_production_mutation(self):
        status = lab.evolution_engine_status(session_id="default")
        self.assertEqual(status["version"], "3.3.0")
        automation = status["automation"]
        self.assertTrue(automation["isolated_candidate_validation"])
        self.assertEqual(automation["candidate_validation_runner"], "ephemeral_github_hosted_runner")
        self.assertFalse(automation["candidate_runner_has_production_secrets"])
        self.assertEqual(automation["candidate_runner_token_permission"], "contents:read")
        self.assertEqual(automation["candidate_version_comparison"], "same_test_suite_baseline_vs_candidate")
        self.assertTrue(automation["candidate_evidence_artifact"])
        self.assertTrue(automation["meta_observer_aggregate_feedback"])
        self.assertFalse(automation["automatic_code_execution"])
        self.assertFalse(automation["automatic_production_changes"])
        self.assertFalse(automation["automatic_deployment"])
        self.assertTrue(automation["human_approval_required"])

    def test_cycle_post_route_invokes_persistent_cycle_runner(self):
        route = next(
            item for item in lab.router.routes
            if getattr(item, "path", None) == "/v1/evolution/engine/cycles"
            and "POST" in getattr(item, "methods", set())
        )
        self.assertIs(route.endpoint, lab.run_evolution_cycle)
        self.assertTrue(route.dependencies)

    def test_cycle_persists_inventory_and_bounded_proposals(self):
        with self.connect() as db:
            db.execute("INSERT INTO chat_messages(session_id) VALUES ('default')")
            db.execute("INSERT INTO memories(session_id) VALUES ('default')")
        result = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        self.assertEqual(result["status"], "completed")
        self.assertGreaterEqual(result["created_count"], 3)
        self.assertFalse(result["code_executed"])
        self.assertFalse(result["production_changed"])
        self.assertEqual(result["inventory"]["chat_messages"], 1)
        self.assertEqual(result["inventory"]["memories"], 1)
        self.assertEqual(lab.evolution_engine_proposals(session_id="default", status="all", limit=30)["count"], result["created_count"])

    def test_scheduled_cycle_is_attributed_and_visible_in_history(self):
        result = lab.run_evolution_cycle(
            lab.EvolutionCycleIn(session_id="scheduled-test", trigger_type="scheduled")
        )
        self.assertEqual(result["trigger_type"], "scheduled")
        status = lab.evolution_engine_status(session_id="scheduled-test")
        self.assertEqual(status["scheduled_cycles_completed"], 1)
        self.assertEqual(status["latest_cycle"]["trigger_type"], "scheduled")
        history = lab.evolution_engine_cycles(session_id="scheduled-test", limit=10)
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["items"][0]["id"], result["cycle_id"])
        self.assertEqual(history["items"][0]["inventory"]["session_id"], "scheduled-test")

    def test_meta_observer_feedback_is_aggregated_and_creates_review_proposal(self):
        feedback = lab.submit_meta_observer_feedback(MetaObserverFeedbackIn(
            session_id="observer-alpha",
            review_priority="high",
            flags=["provider_failures", "no_source_language:openai"],
            signals=[{
                "provider": "openai", "word_count": 14,
                "source_language_detected": False,
                "uncertainty_language_detected": False,
            }],
        ))
        self.assertEqual(feedback["status"], "recorded")
        self.assertFalse(feedback["raw_answers_saved"])
        self.assertFalse(feedback["task_text_saved"])
        with self.connect() as db:
            row = db.execute(
                "SELECT flags_json, signals_json FROM evolution_observer_feedback WHERE session_id=?",
                ("observer-alpha",),
            ).fetchone()
        self.assertIn("provider_failures", row["flags_json"])
        self.assertNotIn("сырой ответ", row["flags_json"] + row["signals_json"])

        cycle = lab.run_evolution_cycle(lab.EvolutionCycleIn(session_id="observer-alpha"))
        proposals = [item for item in cycle["created_proposals"] if item["key"].startswith("meta-observer:")]
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]["risk"], "medium")
        self.assertIn("meta_observer_aggregate_flags", cycle["adaptive_feedback_sources"])
        self.assertFalse(cycle["code_executed"])
        self.assertFalse(cycle["production_changed"])

    def test_meta_observer_feedback_deduplicates_and_is_session_scoped(self):
        body = MetaObserverFeedbackIn(
            session_id="observer-alpha",
            review_priority="critical",
            flags=["human_review_required_by_risk_level"],
            signals=[],
        )
        first = lab.submit_meta_observer_feedback(body)
        second = lab.submit_meta_observer_feedback(body)
        self.assertEqual(first["status"], "recorded")
        self.assertEqual(second["status"], "duplicate")
        alpha = lab.run_evolution_cycle(lab.EvolutionCycleIn(session_id="observer-alpha"))
        beta = lab.run_evolution_cycle(lab.EvolutionCycleIn(session_id="observer-beta"))
        self.assertTrue(any(item["key"].startswith("meta-observer:") for item in alpha["created_proposals"]))
        self.assertFalse(any(item["key"].startswith("meta-observer:") for item in beta["created_proposals"]))

    def test_meta_observer_feedback_rejects_unknown_flags(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as error:
            lab.submit_meta_observer_feedback(MetaObserverFeedbackIn(
                session_id="observer-alpha",
                review_priority="normal",
                flags=["execute_code:please"],
            ))
        self.assertEqual(error.exception.status_code, 422)

    def test_meta_observer_feedback_route_is_authenticated(self):
        route = next(
            item for item in lab.router.routes
            if getattr(item, "path", None) == "/v1/evolution/engine/observer-feedback"
            and "POST" in getattr(item, "methods", set())
        )
        self.assertTrue(route.dependencies)

    def test_invalid_cycle_trigger_is_rejected(self):
        from pydantic import ValidationError
        with self.assertRaises(ValidationError):
            lab.EvolutionCycleIn(trigger_type="external")

    def test_repeated_cycle_does_not_duplicate_pending_proposals(self):
        first = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        second = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        self.assertGreater(first["created_count"], 0)
        self.assertEqual(second["created_count"], 0)
        self.assertEqual(lab.evolution_engine_proposals(session_id="default", status="all", limit=30)["count"], first["created_count"])

    def test_rejected_proposal_is_not_created_or_shown_again(self):
        first = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        proposal_id = first["created_proposals"][0]["id"]
        lab.decide_evolution_proposal(
            proposal_id,
            lab.EvolutionDecisionIn(decision="reject", note="Не подходит"),
        )
        second = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        self.assertEqual(second["created_count"], 0)
        visible = lab.evolution_engine_proposals(session_id="default", status="all", limit=100)
        self.assertEqual(visible["count"], first["created_count"])
        self.assertEqual(sum(item["proposal_key"] == first["created_proposals"][0]["key"] for item in visible["items"]), 1)

    def test_legacy_duplicate_rows_are_collapsed_to_latest_per_key(self):
        cycle = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        item = cycle["created_proposals"][0]
        with self.connect() as db:
            db.execute(
                "INSERT INTO evolution_engine_proposals(id, cycle_id, session_id, proposal_key, title, problem, proposal, risk, acceptance_json) "
                "SELECT ?, cycle_id, session_id, proposal_key, title, problem, proposal, risk, acceptance_json "
                "FROM evolution_engine_proposals WHERE id=?",
                ("legacy-duplicate", item["id"]),
            )
        visible = lab.evolution_engine_proposals(session_id="default", status="all", limit=100)
        self.assertEqual(visible["count"], cycle["created_count"])
        self.assertEqual(sum(row["proposal_key"] == item["key"] for row in visible["items"]), 1)

    def test_approval_is_audited_but_does_not_execute_code(self):
        cycle = lab.run_evolution_cycle(lab.EvolutionCycleIn())
        proposal_id = cycle["created_proposals"][0]["id"]
        result = lab.decide_evolution_proposal(
            proposal_id,
            lab.EvolutionDecisionIn(decision="approve", note="Проверено владельцем"),
        )
        self.assertEqual(result["status"], "approved")
        self.assertFalse(result["code_executed"])
        self.assertFalse(result["production_changed"])
        self.assertEqual(lab.evolution_engine_status(session_id="default")["proposals"]["approved"], 1)
        self.assertEqual(lab.evolution_engine_audit(session_id="default", limit=30)["count"], 2)

    def test_decision_is_session_scoped_and_single_use(self):
        cycle = lab.run_evolution_cycle(lab.EvolutionCycleIn(session_id="alpha"))
        proposal_id = cycle["created_proposals"][0]["id"]
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as missing:
            lab.decide_evolution_proposal(
                proposal_id,
                lab.EvolutionDecisionIn(session_id="beta", decision="approve"),
            )
        self.assertEqual(missing.exception.status_code, 404)
        lab.decide_evolution_proposal(
            proposal_id,
            lab.EvolutionDecisionIn(session_id="alpha", decision="reject"),
        )
        with self.assertRaises(HTTPException) as conflict:
            lab.decide_evolution_proposal(
                proposal_id,
                lab.EvolutionDecisionIn(session_id="alpha", decision="approve"),
            )
        self.assertEqual(conflict.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
