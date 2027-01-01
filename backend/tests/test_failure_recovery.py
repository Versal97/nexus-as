import unittest

from backend.app.agent_orchestrator import (
    build_recovery_context, coding_execution_status,
    completed_step_numbers_from_runs,
)
from backend.app.agent_execution import resolve_task_status_from_ledger, completed_step_records


class FailureRecoveryContextTests(unittest.TestCase):
    def test_coding_step_is_failed_when_python_ast_validation_fails(self):
        self.assertEqual(
            coding_execution_status({"check": "python_ast_parse", "valid": False}),
            "failed",
        )
        self.assertEqual(
            coding_execution_status({"check": "python_ast_parse", "valid": True}),
            "completed",
        )
        self.assertEqual(coding_execution_status(None), "completed")

    def test_task_finalization_waits_for_active_and_missing_steps(self):
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [{"step_number": 1, "status": "completed"}], 1
            ), "planned",
        )
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [{"step_number": 1, "status": "failed"}], 0
            ), "planned",
        )
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1}, [
                    {"step_number": 1, "status": "running"},
                    {"step_number": 1, "status": "failed"},
                ], 0
            ), "failed",
        )
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1}, [
                    {"step_number": 1, "status": "failed"},
                    {"step_number": 1, "status": "running"},
                ], 0
            ), "planned",
        )
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1}, [
                    {"step_number": 1, "status": "running"},
                    {"step_number": 1, "status": "completed"},
                ], 0
            ), "completed",
        )
        self.assertEqual(
            resolve_task_status_from_ledger(
                {1, 2}, [{"step_number": 1, "status": "completed"}], 0,
                blocked_count=1, blocked_step_numbers={2},
            ), "failed",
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

    def test_execute_step_dependencies_use_latest_attempt_status(self):
        rows = [
            {"step_number": 1, "status": "completed"},
            {"step_number": 1, "status": "failed"},
            {"step_number": 2, "status": "completed"},
        ]
        self.assertEqual(completed_step_numbers_from_runs(rows), {2})

    def test_latest_failure_supersedes_an_older_completion(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 3, "capability": "research", "status": "completed", "result": "old success"},
                {"step_number": 3, "capability": "research", "status": "failed", "result": "new failure"},
            ],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [])
        self.assertEqual(context["failed_or_blocked_steps"][0]["result"], "new failure")

    def test_completed_step_lookup_uses_latest_attempt_not_any_old_success(self):
        rows = [
            {"id": "run-old", "step_number": 4, "status": "completed"},
            {"id": "run-new", "step_number": 4, "status": "failed"},
            {"id": "run-ok", "step_number": 5, "status": "completed"},
        ]
        self.assertEqual(
            completed_step_records(rows),
            {5: {"run_id": "run-ok"}},
        )

    def test_interrupted_running_step_is_recoverable_without_live_claim(self):
        context = build_recovery_context(
            "Задача",
            {},
            [{"step_number": 1, "capability": "research", "status": "running",
              "result": "", "claim_active": 0}],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [])
        self.assertEqual(
            context["failed_or_blocked_steps"],
            [{
                "step_number": 1,
                "capability": "research",
                "status": "interrupted",
                "result": "Шаг остался в статусе running без действующей блокировки; вероятно, выполнение прервалось.",
            }],
        )

    def test_active_running_step_is_not_recovered_concurrently(self):
        context = build_recovery_context(
            "Задача",
            {},
            [{"step_number": 1, "capability": "research", "status": "running",
              "result": "", "claim_active": 1}],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [])
        self.assertEqual(context["failed_or_blocked_steps"], [])

    def test_latest_completion_clears_an_interrupted_run(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 1, "capability": "research", "status": "running", "result": ""},
                {"step_number": 1, "capability": "research", "status": "completed", "result": "done"},
            ],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [1])
        self.assertEqual(context["failed_or_blocked_steps"], [])

    def test_invalid_step_numbers_and_unknown_statuses_are_ignored(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 0, "status": "failed"},
                {"step_number": "bad", "status": "failed"},
                {"step_number": 1, "status": "running", "claim_active": 1},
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

    def test_active_running_retry_suppresses_older_failure_for_same_step(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 2, "capability": "research", "status": "failed",
                 "result": "Предыдущая попытка не удалась."},
                {"step_number": 2, "capability": "research", "status": "running",
                 "result": "", "claim_active": 1},
            ],
        )
        self.assertEqual(context["completed_step_numbers_do_not_repeat"], [])
        self.assertEqual(context["failed_or_blocked_steps"], [])

    def test_recovery_keeps_only_latest_failed_attempt_per_step(self):
        context = build_recovery_context(
            "Задача",
            {},
            [
                {"step_number": 3, "capability": "research", "status": "failed",
                 "result": "Старая ошибка."},
                {"step_number": 3, "capability": "research", "status": "running",
                 "result": "", "claim_active": 0},
            ],
        )
        self.assertEqual(len(context["failed_or_blocked_steps"]), 1)
        self.assertEqual(context["failed_or_blocked_steps"][0]["status"], "interrupted")
        self.assertIn("без действующей блокировки", context["failed_or_blocked_steps"][0]["result"])



if __name__ == "__main__":
    unittest.main()
