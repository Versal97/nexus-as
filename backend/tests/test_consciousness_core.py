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


if __name__ == "__main__":
    unittest.main()
