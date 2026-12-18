import unittest

from backend.app.agent_orchestrator import build_recovery_context


class FailureRecoveryContextTests(unittest.TestCase):
    def test_completed_steps_are_preserved_and_never_replanned(self):
        context = build_recovery_context(
            "Сделать проект",
            {
                "selected_approach": "Основной вариант",
                "alternatives": [{"name": "Запасной"}],
                "fallback_plan": "Резерв",
                "steps": [{"number": 1}, {"number": 2}],
            },
            [
                {"step_number": 1, "capability": "coding", "status": "completed", "result": "saved"},
                {"step_number": 2, "capability": "research", "status": "failed", "result": "timeout"},
            ],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [1])
        self.assertEqual([x["step_number"] for x in context["failed_or_blocked_steps"]], [2])
        self.assertEqual(context["failed_or_blocked_steps"][0]["result"], "timeout")

    def test_latest_completion_wins_over_an_older_failure(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 3, "capability": "research", "status": "failed", "result": "old failure"},
                {"step_number": 3, "capability": "research", "status": "completed", "result": "done"},
            ],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [3])
        self.assertEqual(context["failed_or_blocked_steps"], [])

    def test_invalid_step_numbers_and_statuses_are_ignored(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 0, "status": "failed"},
                {"step_number": "bad", "status": "failed"},
                {"step_number": 1, "status": "running"},
            ],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [])
        self.assertEqual(context["failed_or_blocked_steps"], [])

    def test_failure_evidence_is_bounded(self):
        context = build_recovery_context(
            "Задача",
            {},
            [{"step_number": 1, "status": "failed", "result": "x" * 3000}],
        )
        self.assertEqual(len(context["failed_or_blocked_steps"][0]["result"]), 1200)


if __name__ == "__main__":
    unittest.main()
