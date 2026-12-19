import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import million_idea_learning as idea_learning
from backend.app import open_ended_intelligence as open_ended
from backend.app import self_learning as learning


class MillionIdeaSkillLearningTests(unittest.TestCase):
    def setUp(self):
        handle, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patches = [
            patch.object(idea_learning, "connect", self.connect),
            patch.object(open_ended, "connect", self.connect),
            patch.object(learning, "connect", self.connect),
        ]
        for item in self.patches:
            item.start()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, content TEXT NOT NULL)"
            )
        idea_learning.init_idea_skill_db()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        os.unlink(self.db_path)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.row_factory = sqlite3.Row
        return db

    def prepare_and_approve(self, session_id="session-a"):
        prepared = idea_learning.prepare_idea_skill(
            idea_learning.PrepareIdeaSkillIn(
                session_id=session_id,
                idea_id="idea-0000000",
                dimension="reasoning",
            )
        )
        self.assertTrue(prepared["created"])
        approved = learning.approve_proposal(
            prepared["proposal_id"],
            learning.ProposalActionIn(session_id=session_id, note="Проверено владельцем."),
        )
        self.assertTrue(approved["approved"])
        return prepared

    def make_evaluation(self, session_id="session-a", idea_id="idea-0000000",
                        proposal_id=None, candidate_gain=0.2):
        baseline = [
            open_ended.CandidateEvaluationItem(
                task_id=f"dev-{i}", passed=True, score=0.5, evidence="Сохранённый baseline"
            ) for i in range(4)
        ]
        candidate = [
            open_ended.CandidateEvaluationItem(
                task_id=f"dev-{i}", passed=True, score=0.5 + candidate_gain,
                evidence="Результат candidate"
            ) for i in range(4)
        ]
        holdout_baseline = [
            open_ended.CandidateEvaluationItem(
                task_id=f"holdout-{i}", passed=True, score=0.5, evidence="Независимый baseline"
            ) for i in range(4)
        ]
        holdout_candidate = [
            open_ended.CandidateEvaluationItem(
                task_id=f"holdout-{i}", passed=True, score=0.5 + candidate_gain,
                evidence="Результат независимого candidate"
            ) for i in range(4)
        ]
        return idea_learning.EvaluateIdeaSkillIn(
            session_id=session_id,
            idea_id=idea_id,
            proposal_id=proposal_id,
            dimension="reasoning",
            baseline=baseline,
            candidate=candidate,
            holdout_baseline=holdout_baseline,
            holdout_candidate=holdout_candidate,
        )

    def test_prepare_creates_pending_proposal_without_activation(self):
        result = idea_learning.prepare_idea_skill(
            idea_learning.PrepareIdeaSkillIn(
                session_id="session-a",
                idea_id="idea-0000000",
                dimension="reasoning",
            )
        )
        self.assertTrue(result["created"])
        self.assertEqual(result["proposal_status"], "pending")
        self.assertFalse(result["active_in_chat"])
        self.assertIsNone(learning.get_active_learning_instruction("session-a"))

    def test_repeated_prepare_is_idempotent_and_creates_one_proposal(self):
        request = idea_learning.PrepareIdeaSkillIn(
            session_id="session-retry",
            idea_id="idea-0000000",
            dimension="reasoning",
        )
        first = idea_learning.prepare_idea_skill(request)
        second = idea_learning.prepare_idea_skill(request)

        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        self.assertEqual(second["status"], "already_prepared")
        self.assertEqual(first["proposal_id"], second["proposal_id"])
        with self.connect() as db:
            proposal_count = db.execute(
                "SELECT COUNT(*) FROM learning_proposals WHERE session_id = ?",
                ("session-retry",),
            ).fetchone()[0]
            link_count = db.execute(
                "SELECT COUNT(*) FROM million_idea_skill_links "
                "WHERE session_id = ? AND idea_id = ?",
                ("session-retry", "idea-0000000"),
            ).fetchone()[0]
        self.assertEqual(proposal_count, 1)
        self.assertEqual(link_count, 1)

    def test_only_approved_proposal_can_be_evaluated(self):
        prepared = idea_learning.prepare_idea_skill(
            idea_learning.PrepareIdeaSkillIn(
                session_id="session-a",
                idea_id="idea-0000000",
                dimension="reasoning",
            )
        )
        body = self.make_evaluation(proposal_id=prepared["proposal_id"])
        with self.assertRaises(HTTPException) as raised:
            idea_learning.evaluate_idea_skill(body)
        self.assertEqual(raised.exception.status_code, 409)

    def test_holdout_qualified_skill_becomes_candidate_then_requires_manual_promotion(self):
        prepared = self.prepare_and_approve()
        result = idea_learning.evaluate_idea_skill(
            self.make_evaluation(proposal_id=prepared["proposal_id"])
        )
        self.assertTrue(result["candidate_created"])
        self.assertEqual(result["evaluation"]["decision"], "eligible_for_human_review")
        self.assertFalse(result["active_in_chat"])
        self.assertFalse(result["model_weights_changed"])
        self.assertIsNone(learning.get_active_learning_instruction("session-a"))

        promoted = learning.promote_learning_version(
            result["version_id"],
            learning.ProposalActionIn(session_id="session-a", note="Ручное подтверждение после тестов."),
        )
        self.assertTrue(promoted["promoted"])
        self.assertIsNotNone(learning.get_active_learning_instruction("session-a"))

    def test_concurrent_evaluations_create_only_one_candidate(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        prepared = self.prepare_and_approve("concurrent-evaluation")
        body = self.make_evaluation(
            session_id="concurrent-evaluation",
            proposal_id=prepared["proposal_id"],
        )
        barrier = Barrier(2)
        original = idea_learning.build_candidate_evaluation

        def synchronized_build(request):
            # Ensure both requests pass the early read-only check before either
            # can reach the final serialized write transaction.
            barrier.wait()
            return original(request)

        def evaluate():
            try:
                return idea_learning.evaluate_idea_skill(body)
            except HTTPException as exc:
                return exc.status_code

        with patch.object(
            idea_learning, "build_candidate_evaluation", side_effect=synchronized_build
        ):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(lambda _: evaluate(), range(2)))

        successful = [item for item in results if isinstance(item, dict)]
        self.assertEqual(len(successful), 1)
        self.assertEqual(results.count(409), 1)
        with self.connect() as db:
            candidates = db.execute(
                "SELECT COUNT(*) FROM learning_versions "
                "WHERE session_id = ? AND proposal_id = ? AND status = 'candidate'",
                ("concurrent-evaluation", prepared["proposal_id"]),
            ).fetchone()[0]
            evaluations = db.execute(
                "SELECT COUNT(*) FROM open_ended_candidate_evaluations "
                "WHERE session_id = ?",
                ("concurrent-evaluation",),
            ).fetchone()[0]
        self.assertEqual(candidates, 1)
        self.assertEqual(evaluations, 1)

    def test_candidate_without_holdout_gain_is_rejected(self):
        prepared = self.prepare_and_approve()
        result = idea_learning.evaluate_idea_skill(
            self.make_evaluation(proposal_id=prepared["proposal_id"], candidate_gain=0.01)
        )
        self.assertFalse(result["candidate_created"])
        self.assertEqual(result["evaluation"]["decision"], "rejected")
        self.assertIsNone(learning.get_active_learning_instruction("session-a"))

    def test_idea_links_are_session_isolated(self):
        prepared = self.prepare_and_approve()
        body = self.make_evaluation(session_id="session-b", proposal_id=prepared["proposal_id"])
        with self.assertRaises(HTTPException) as raised:
            idea_learning.evaluate_idea_skill(body)
        self.assertEqual(raised.exception.status_code, 404)


    def test_next_idea_finds_first_gap_instead_of_skipping_to_max(self):
        idea_learning.prepare_idea_skill(
            idea_learning.PrepareIdeaSkillIn(
                session_id="session-a",
                idea_id="idea-0000005",
                dimension="reasoning",
            )
        )
        result = idea_learning.next_unprepared_idea("session-a")
        self.assertEqual(result["idea"]["id"], "idea-0000000")

    def test_learning_routes_are_registered(self):
        route_names = {route.path.rstrip("/").rsplit("/", 1)[-1] for route in idea_learning.router.routes}
        self.assertTrue({"next", "prepare", "evaluate", "skills"}.issubset(route_names))

    def test_catalog_bounds_are_enforced(self):
        with self.assertRaises(HTTPException) as raised:
            idea_learning.prepare_idea_skill(
                idea_learning.PrepareIdeaSkillIn(
                    session_id="session-a",
                    idea_id="idea-1000000",
                    dimension="reasoning",
                )
            )
        self.assertEqual(raised.exception.status_code, 404)


    def test_next_idea_uses_database_to_find_gap_after_large_prefix(self):
        with self.connect() as db:
            db.executemany(
                "INSERT INTO million_idea_skill_links "
                "(id, session_id, idea_id, ordinal, dimension, proposal_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (f"link-{i}", "session-large", f"idea-{i:07d}", i,
                     "reasoning", i + 1, "2026-12-19T00:00:00+00:00")
                    for i in list(range(1000)) + [1001]
                ],
            )
        result = idea_learning.next_unprepared_idea("session-large")
        self.assertEqual(result["idea"]["id"], "idea-0001000")
        self.assertEqual(result["prepared_ideas"], 1000)



if __name__ == "__main__":
    unittest.main()
