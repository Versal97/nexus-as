import unittest

from fastapi import HTTPException

from backend.app.agent_execution import (
    final_task_status, is_retryable_step_claim_conflict, select_executable_steps, workspace_path_for_step,
    completed_step_records, coding_steps_requiring_execution,
    assess_execution_evidence, summarize_verification, effective_step_status,
    unmet_dependencies,
)


class AgentExecutionLoopTests(unittest.TestCase):
    def test_selects_only_supported_steps_without_confirmation(self):
        ready, blocked = select_executable_steps([
            {"number": 1, "capability": "research"},
            {"number": 2, "capability": "coding"},
            {"number": 3, "capability": "images"},
            {"number": 4, "capability": "research", "requires_confirmation": True},
        ])
        self.assertEqual([step["number"] for step in ready], [1, 2])
        self.assertEqual([item["step_number"] for item in blocked], [3, 4])
        self.assertTrue(all(item["status"] == "blocked" for item in blocked))


    def test_invalid_plan_container_fails_closed_instead_of_crashing(self):
        for malformed in (None, 7, "steps", {"number": 1}):
            with self.subTest(malformed=malformed):
                ready, blocked = select_executable_steps(malformed)
                self.assertEqual(ready, [])
                self.assertEqual(len(blocked), 1)
                self.assertEqual(blocked[0]["status"], "blocked")

    def test_malformed_step_is_reported_as_blocked_not_silently_ignored(self):
        ready, blocked = select_executable_steps([
            {"number": 1, "capability": "research"},
            None,
        ])
        self.assertEqual([step["number"] for step in ready], [1])
        self.assertEqual(blocked, [{
            "step_number": 2,
            "status": "blocked",
            "reason": "Шаг плана повреждён: ожидался объект шага.",
        }])

    def test_oversized_persisted_plan_fails_closed_instead_of_truncating(self):
        steps = [{"number": index, "capability": "research"} for index in range(1, 14)]
        ready, blocked = select_executable_steps(steps)
        self.assertEqual(ready, [])
        self.assertEqual(len(blocked), 1)
        self.assertEqual(blocked[0]["status"], "blocked")
        self.assertIn("больше 12 шагов", blocked[0]["reason"])

    def test_duplicate_or_invalid_step_numbers_fail_closed(self):
        invalid_plans = (
            [{"number": 1, "capability": "research"}, {"number": 1, "capability": "coding"}],
            [{"number": True, "capability": "research"}],
            [{"number": 0, "capability": "research"}],
            [{"number": 13, "capability": "research"}],
            [{"number": "1", "capability": "research"}],
            [{"capability": "research"}],
        )
        for steps in invalid_plans:
            with self.subTest(steps=steps):
                ready, blocked = select_executable_steps(steps)
                self.assertEqual(ready, [])
                self.assertEqual(len(blocked), 1)
                self.assertEqual(blocked[0]["status"], "blocked")
                self.assertIn("Нумерация шагов", blocked[0]["reason"])

    def test_empty_persisted_plan_fails_closed_with_explanation(self):
        ready, blocked = select_executable_steps([])
        self.assertEqual(ready, [])
        self.assertEqual(len(blocked), 1)
        self.assertEqual(blocked[0]["status"], "blocked")
        self.assertIn("не содержит шагов", blocked[0]["reason"])

    def test_dependent_step_is_blocked_when_prerequisite_is_unsupported(self):
        ready, blocked = select_executable_steps([
            {"number": 1, "capability": "images"},
            {"number": 2, "capability": "coding", "depends_on": [1]},
            {"number": 3, "capability": "research"},
        ])
        self.assertEqual([step["number"] for step in ready], [3])
        self.assertEqual([item["step_number"] for item in blocked], [1, 2])

    def test_confirmation_gate_blocks_dependent_steps(self):
        ready, blocked = select_executable_steps([
            {"number": 1, "capability": "research", "requires_confirmation": True},
            {"number": 2, "capability": "research", "depends_on": [1]},
        ])
        self.assertEqual(ready, [])
        self.assertEqual([item["step_number"] for item in blocked], [1, 2])

    def test_runtime_failure_leaves_dependent_step_unmet(self):
        step = {"number": 2, "depends_on": [1]}
        self.assertEqual(unmet_dependencies(step, set()), [1])
        self.assertEqual(unmet_dependencies(step, {1}), [])

    def test_invalid_runtime_dependency_fails_closed(self):
        self.assertTrue(unmet_dependencies({"depends_on": [True]}, {1}))
        self.assertTrue(unmet_dependencies({"depends_on": "1"}, {1}))

    def test_retry_reuses_completed_step_records_and_ignores_invalid_rows(self):
        records = completed_step_records([
            {"id": "run-1", "step_number": 1, "status": "completed"},
            {"id": "run-2", "step_number": "2", "status": "completed"},
            {"id": "run-3", "step_number": 3, "status": "running"},
            {"id": "run-4", "step_number": 4, "status": "failed"},
            {"id": "run-5", "step_number": "bad", "status": "completed"},
            {"id": "run-6", "step_number": 13, "status": "completed"},
            None,
        ])
        self.assertEqual(records, {
            1: {"run_id": "run-1"},
            2: {"run_id": "run-2"},
        })

    def test_retry_does_not_create_workspace_when_all_coding_steps_completed(self):
        coding_steps = [
            {"number": 1, "capability": "coding"},
            {"number": 2, "capability": "coding"},
        ]
        completed = {1: {"run_id": "run-1"}, 2: {"run_id": "run-2"}}
        self.assertEqual(coding_steps_requiring_execution(coding_steps, completed), [])

    def test_retry_creates_workspace_for_remaining_coding_step(self):
        coding_steps = [
            {"number": 1, "capability": "coding"},
            {"number": 2, "capability": "coding"},
        ]
        completed = {1: {"run_id": "run-1"}}
        self.assertEqual(
            coding_steps_requiring_execution(coding_steps, completed),
            [{"number": 2, "capability": "coding"}],
        )

    def test_task_ledger_closes_only_after_terminal_execution(self):
        self.assertEqual(final_task_status(2, 2, 0), "completed")
        self.assertEqual(final_task_status(1, 2, 0), "failed")
        self.assertEqual(final_task_status(0, 0, 2), "planned")
        self.assertEqual(final_task_status(1, 1, 1), "failed")
        self.assertEqual(final_task_status(0, 1, 1, retryable_blocked=True), "planned")
        self.assertEqual(final_task_status(1, 2, 1, retryable_blocked=True), "planned")

    def test_only_step_claim_conflicts_are_retryable(self):
        self.assertTrue(is_retryable_step_claim_conflict(HTTPException(
            409, "Этот шаг уже выполняется в другом запросе."
        )))
        self.assertTrue(is_retryable_step_claim_conflict(HTTPException(
            409, "Этот шаг уже успешно выполнен."
        )))
        self.assertFalse(is_retryable_step_claim_conflict(HTTPException(
            409, "Эта задача уже закрыта."
        )))
        self.assertFalse(is_retryable_step_claim_conflict(HTTPException(
            409, "Сначала выполни необходимые шаги: 1"
        )))
        self.assertFalse(is_retryable_step_claim_conflict(HTTPException(
            503, "Модель недоступна."
        )))


    def test_deterministic_math_expected_value_is_verified(self):
        evidence = assess_execution_evidence("mathematical_reasoning", {"result": {
            "value": 20, "expected": 20, "expected_match": True,
        }})
        self.assertEqual(evidence["status"], "calculation_verified")
        self.assertTrue(evidence["independent_verification"])
        self.assertIn("expected_value_compared", evidence["checks"])

    def test_math_without_expected_value_is_not_overstated_as_verified(self):
        evidence = assess_execution_evidence("mathematical_reasoning", {"result": {
            "value": 20, "expected": None, "expected_match": None,
        }})
        self.assertEqual(evidence["status"], "calculation_completed")
        self.assertFalse(evidence["independent_verification"])

    def test_runtime_snapshot_verification_is_scoped_to_api_process(self):
        evidence = assess_execution_evidence("runtime_inspection", {"result": {"runtime": "versal-api"}})
        self.assertEqual(evidence["status"], "runtime_snapshot_captured")
        self.assertEqual(evidence["scope"], "current_api_process_only")
        self.assertTrue(evidence["independent_verification"])
        self.assertIn("всего хоста", evidence["limitations"][0])

    def test_python_code_is_only_marked_syntax_validated(self):
        valid = assess_execution_evidence("coding", {"result": {
            "validation": {"check": "python_ast_parse", "valid": True}
        }})
        invalid = assess_execution_evidence("coding", {"result": {
            "validation": {"check": "python_ast_parse", "valid": False}
        }})
        self.assertEqual(valid["status"], "syntax_validated")
        self.assertFalse(valid["independent_verification"])
        self.assertEqual(invalid["status"], "syntax_check_failed")
        self.assertIn("не запускает код", valid["limitations"][0])

    def test_non_code_model_outputs_are_not_treated_as_verified(self):
        for capability in ("research", "conversation"):
            evidence = assess_execution_evidence(capability, {"result": "Ответ модели"})
            self.assertEqual(evidence["status"], "model_output_unverified")
            self.assertFalse(evidence["independent_verification"])

    def test_verification_summary_distinguishes_execution_and_evidence(self):
        summary = summarize_verification([
            {"status": "completed", "verification": {"status": "syntax_validated"}},
            {"status": "completed", "verification": {"status": "model_output_unverified"}},
            {"status": "blocked"},
            {"status": "failed"},
        ])
        self.assertEqual(summary["counts"], {
            "syntax_validated": 1,
            "model_output_unverified": 1,
            "not_executed": 1,
            "execution_failed": 1,
        })
        self.assertFalse(summary["independently_verified_task_completion"])


    def test_failed_python_syntax_validation_fails_the_coding_step(self):
        self.assertEqual(
            effective_step_status("completed", {"status": "syntax_check_failed"}),
            "failed",
        )
        self.assertEqual(
            effective_step_status("completed", {"status": "syntax_validated"}),
            "completed",
        )
        self.assertEqual(
            effective_step_status("failed", {"status": "model_output_unverified"}),
            "failed",
        )

    def test_generated_paths_are_relative_and_step_scoped(self):
        self.assertEqual(
            workspace_path_for_step({"number": 2, "description": "Написать Python скрипт"}),
            "generated/step-02.py",
        )
        self.assertEqual(
            workspace_path_for_step({"number": 1, "description": "Подготовить отчёт"}),
            "generated/step-01.md",
        )
        self.assertNotIn("..", workspace_path_for_step({"number": 1, "description": "Создать код"}))


if __name__ == "__main__":
    unittest.main()
