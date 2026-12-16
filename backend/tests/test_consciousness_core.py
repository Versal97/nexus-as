import unittest

from backend.app.consciousness_core import build_consciousness_state, _owner_id


class ConsciousnessCoreTests(unittest.TestCase):
    def test_state_is_honest_about_subjective_consciousness(self):
        state = build_consciousness_state("user:1", [], [])
        self.assertEqual(state["subjective_consciousness"], "not_established")
        self.assertFalse(state["capabilities"]["subjective_feelings"])
        self.assertFalse(state["capabilities"]["autonomous_weight_training"])

    def test_state_counts_persistent_goals_and_experiences(self):
        goals = [
            {"id": "g1", "title": "goal", "status": "active"},
            {"id": "g2", "title": "done", "status": "completed"},
        ]
        experiences = [{"id": "e1", "event_type": "correction", "summary": "fixed"}]
        state = build_consciousness_state("user:1", goals, experiences)
        self.assertEqual(state["counts"]["active_goals"], 1)
        self.assertEqual(state["counts"]["recent_experiences"], 1)
        self.assertEqual(state["active_goals"][0]["id"], "g1")

    def test_owners_are_isolated(self):
        self.assertEqual(_owner_id({"type": "user", "user_id": "abc"}), "user:abc")
        self.assertEqual(_owner_id({"type": "service"}), "service-token-owner")


class ConsciousnessPersistenceCrudTests(unittest.TestCase):
    def setUp(self):
        import sqlite3
        from unittest.mock import patch
        from backend.app.consciousness_core import init_consciousness_db
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        init_consciousness_db(lambda: self.db)
        self.connect_patch = patch("backend.app.consciousness_core.connect", return_value=self.db)
        self.connect_patch.start()
    def tearDown(self):
        self.connect_patch.stop()
        self.db.close()
    def test_goal_lifecycle_and_experience_journal_persist(self):
        from backend.app.consciousness_core import GoalIn, GoalUpdateIn, ExperienceIn, create_goal, update_goal, add_experience, consciousness_state
        principal = {"type": "user", "user_id": "owner-a"}
        goal = create_goal(GoalIn(title="Улучшить проверку гипотез", priority=5), principal)
        self.assertTrue(goal["created"])
        self.assertEqual(goal["status"], "active")
        update = update_goal(goal["id"], GoalUpdateIn(status="completed"), principal)
        self.assertEqual(update["status"], "completed")
        experience = add_experience(ExperienceIn(session_id="a" * 32, event_type="correction", summary="Исправлена проверка граничного случая", outcome="Повторный тест пройден"), principal)
        self.assertTrue(experience["recorded"])
        state = consciousness_state(principal)
        self.assertEqual(state["counts"]["active_goals"], 0)
        self.assertEqual(state["counts"]["recent_experiences"], 1)
        self.assertEqual(state["recent_experiences"][0]["event_type"], "correction")
    def test_goals_are_owner_scoped(self):
        from backend.app.consciousness_core import GoalIn, create_goal, list_goals, consciousness_state
        create_goal(GoalIn(title="Личная цель владельца A"), {"type": "user", "user_id": "owner-a"})
        self.assertEqual(list_goals({"type": "user", "user_id": "owner-b"})["goals"], [])
        self.assertEqual(consciousness_state({"type": "user", "user_id": "owner-b"})["counts"]["active_goals"], 0)


if __name__ == "__main__":
    unittest.main()
