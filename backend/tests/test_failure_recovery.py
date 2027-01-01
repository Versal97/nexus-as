import unittest

from backend.app.agent_orchestrator import build_recovery_context
from backend.app.agent_execution import resolve_task_status_from_ledger


class FailureRecoveryContextTests(unittest.TestCase):
    def test_task_remains_planned_while_any_worker_holds_a_live_claim(self):
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [{"step_number": 1, "status": "completed"}], 1
            ),
            "planned",
        )

    def test_task_remains_recoverable_when_running_record_has_no_live_claim(self):
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1}, [{"step_number": 1, "status": "running"}], 0
            ),
            "planned",
        )

    def test_task_stays_open_when_a_failed_step_exists_but_another_step_is_missing(self):
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [{"step_number": 1, "status": "failed"}], 0
            ),
            "planned",
        )

    def test_completed_retry_supersedes_an_older_running_record(self):
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1}, [
                    {"step_number": 1, "status": "running"},
                    {"step_number": 1, "status": "completed"},
                ], 0
            ),
            "completed",
        )

    def test_task_closes_only_after_all_ready_steps_are_persisted_completed(self):
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [
                    {"step_number": 1, "status": "completed"},
                    {"step_number": 2, "status": "completed"},
                ], 0
            ),
            "completed",
        )
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [{"step_number": 1, "status": "failed"}], 0
            ),
            "failed",
        )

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

    def test_unrecorded_unsupported_step_is_added_as_blocked_recovery_evidence(self):
        context = build_recovery_context(
            "Создать изображение",
            {"steps": [
                {"number": 1, "capability": "images", "description": "Создать изображение"},
                {"number": 2, "capability": "research", "description": "Проверить результат"},
            ]},
            [],
        )
        self.assertEqual(
            context["failed_or_blocked_steps"],
            [{
                "step_number": 1,
                "capability": "images",
                "status": "blocked",
                "result": "Этот модуль пока не подключён к исполнителю.",
            }],
        )

    def test_confirmation_gate_and_dependent_steps_are_recoverable(self):
        context = build_recovery_context(
            "Опубликовать приложение",
            {"steps": [
                {"number": 1, "capability": "research", "requires_confirmation": True},
                {"number": 2, "capability": "coding", "depends_on": [1]},
                {"number": 3, "capability": "conversation"},
            ]},
            [],
        )
        self.assertEqual(
            [item["step_number"] for item in context["failed_or_blocked_steps"]],
            [1, 2],
        )
        self.assertEqual(
            [item["status"] for item in context["failed_or_blocked_steps"]],
            ["blocked", "blocked"],
        )

    def test_completed_unrecorded_step_is_not_marked_blocked(self):
        context = build_recovery_context(
            "Задача",
            {"steps": [{"number": 1, "capability": "images"}]},
            [{"step_number": 1, "capability": "images", "status": "completed", "result": "done"}],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [1])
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
