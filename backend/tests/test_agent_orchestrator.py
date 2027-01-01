import unittest
import json
from unittest.mock import patch

from backend.app.agent_orchestrator import (
    validate_plan, execution_block_reason, runtime_snapshot, EXECUTABLE_CAPABILITIES,
    ExecuteStepIn, execute_step, DETERMINISTIC_EXECUTABLE_CAPABILITIES,
    build_recovery_context,
)
from backend.app.agent_execution import resolve_task_status_from_ledger


class IntelligencePlanTests(unittest.TestCase):
    def test_plan_is_bounded_and_numbered(self):
        plan = validate_plan({
            "title": "Проект",
            "summary": "План",
            "steps": [
                {"description": "Изучить задачу", "deliverable": "Требования", "capability": "research"},
                {"description": "Проверить результат", "deliverable": "Отчёт", "capability": "unknown"},
            ],
            "risks": ["Нет доступа к внешнему сервису"],
            "completion_criteria": ["Тесты проходят"],
        })
        self.assertEqual([x["number"] for x in plan["steps"]], [1, 2])
        self.assertEqual(plan["steps"][1]["capability"], "conversation")
        self.assertEqual(plan["risks"], ["Нет доступа к внешнему сервису"])

    def test_empty_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_plan({"steps": []})


    def test_only_read_only_capabilities_can_execute(self):
        self.assertIsNone(execution_block_reason({"capability": "conversation"}))
        self.assertIsNone(execution_block_reason({"capability": "research"}))
        self.assertIsNone(execution_block_reason({"capability": "coding"}))

    def test_coding_is_executable_only_through_project_workspace(self):
        from backend.app.agent_orchestrator import EXECUTABLE_CAPABILITIES, ExecuteStepIn
        self.assertIn("coding", EXECUTABLE_CAPABILITIES)
        from backend.app.agent_orchestrator import CAPABILITIES
        coding = next(item for item in CAPABILITIES if item["id"] == "coding")
        self.assertEqual(coding["status"], "partial")
        request = ExecuteStepIn(task_id="task-1", step_number=1, session_id="session-a",
                                project_id="project-1", file_path="src/main.py")
        self.assertEqual(request.file_path, "src/main.py")

    def test_mathematical_reasoning_is_executable_without_provider(self):
        self.assertIn("mathematical_reasoning", DETERMINISTIC_EXECUTABLE_CAPABILITIES)
        self.assertIsNone(execution_block_reason({"capability": "mathematical_reasoning"}))
        plan = validate_plan({"steps": [{
            "description": "Calculate rectangle area",
            "capability": "mathematical_reasoning",
            "calculation": {"expression": "width * height", "variables": {"width": 4, "height": 5}},
        }]})
        self.assertEqual(plan["steps"][0]["calculation"]["expression"], "width * height")

    def test_runtime_inspection_is_an_executable_read_only_capability(self):
        self.assertIn("runtime_inspection", EXECUTABLE_CAPABILITIES)
        self.assertIsNone(execution_block_reason({"capability": "runtime_inspection"}))

    def test_runtime_snapshot_exposes_diagnostics_without_execution_or_secrets(self):
        snapshot = runtime_snapshot()
        self.assertEqual(snapshot["runtime"], "versal-api")
        self.assertEqual(snapshot["access_policy"]["mode"], "read_only_introspection")
        self.assertFalse(snapshot["access_policy"]["shell_execution"])
        self.assertFalse(snapshot["access_policy"]["arbitrary_python_execution"])
        self.assertFalse(snapshot["access_policy"]["environment_values_exposed"])
        self.assertFalse(snapshot["access_policy"]["production_database_records_exposed"])
        self.assertGreaterEqual(snapshot["uptime_seconds"], 0)
        self.assertIn("python", snapshot)
        self.assertIn("dependencies", snapshot["application"])
        self.assertNotIn("OPENAI_API_KEY", str(snapshot))
        self.assertNotIn("NEXUS_API_TOKEN", str(snapshot))

    def test_planner_can_select_runtime_inspection(self):
        plan = validate_plan({"steps": [{"description": "Inspect the VERSAL runtime", "capability": "runtime_inspection"}]})
        self.assertEqual(plan["steps"][0]["capability"], "runtime_inspection")
    def test_confirmation_gate_blocks_execution(self):
        reason = execution_block_reason({
            "capability": "research",
            "requires_confirmation": True,
        })
        self.assertIn("подтверждение", reason)

    def test_untrusted_capability_is_not_accepted(self):
        plan = validate_plan({"steps": [{"description": "Run command", "capability": "admin_shell"}]})
        self.assertEqual(plan["steps"][0]["capability"], "conversation")
        self.assertFalse(plan["steps"][0]["requires_confirmation"])


    def test_latest_failed_retry_supersedes_older_interrupted_run(self):
        status = resolve_task_status_from_ledger(
            {1},
            [
                {"step_number": 1, "status": "running"},
                {"step_number": 1, "status": "failed"},
            ],
            active_claim_count=0,
        )
        self.assertEqual(status, "failed")

    def test_latest_successful_retry_supersedes_older_failed_run(self):
        status = resolve_task_status_from_ledger(
            {1},
            [
                {"step_number": 1, "status": "failed"},
                {"step_number": 1, "status": "running"},
                {"step_number": 1, "status": "completed"},
            ],
            active_claim_count=0,
        )
        self.assertEqual(status, "completed")

    def test_active_claim_keeps_task_open_even_after_terminal_records(self):
        status = resolve_task_status_from_ledger(
            {1},
            [{"step_number": 1, "status": "completed"}],
            active_claim_count=1,
        )
        self.assertEqual(status, "planned")

    def test_recovery_context_preserves_bounded_original_plan(self):
        plan = {
            "title": "Исходная задача",
            "summary": "Проверить интеграцию памяти и планировщика",
            "selected_approach": "Сначала проверить границы транзакций",
            "alternatives": [{"name": "Изолированные проверки", "pros": ["Безопасно"], "cons": []}],
            "fallback_plan": "Откатить только проблемный шаг",
            "steps": [
                {"number": 1, "description": "Проверить память", "deliverable": "Отчёт",
                 "capability": "research", "depends_on": []},
                {"number": 2, "description": "Проверить планировщик", "deliverable": "Тесты",
                 "capability": "coding", "depends_on": [1]},
            ],
        }
        context = build_recovery_context(
            "Проверить интеграцию",
            plan,
            [{"step_number": 2, "status": "failed", "capability": "coding",
              "result": "Тест не прошёл"}],
        )
        self.assertEqual(context["original_plan"]["title"], plan["title"])
        self.assertEqual(context["original_plan"]["selected_approach"], plan["selected_approach"])
        self.assertEqual(context["original_plan"]["steps"], plan["steps"])
        self.assertEqual(context["original_plan"]["fallback_plan"], plan["fallback_plan"])
        self.assertEqual(context["failed_or_blocked_steps"][0]["step_number"], 2)


class DeterministicMathExecutionTests(unittest.TestCase):
    def _execute(self, calculation):
        row = {
            "task": "Проверить вычисление",
            "plan_json": json.dumps({"steps": [{
                "number": 1,
                "description": "Вычислить выражение",
                "deliverable": "Численный результат",
                "capability": "mathematical_reasoning",
                "requires_confirmation": False,
                "depends_on": [],
                "calculation": calculation,
            }]}),
            "status": "planned",
        }

        class Cursor:
            def fetchone(self):
                return row

            def fetchall(self):
                return []

        class Database:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                return Cursor()

        with patch("backend.app.agent_orchestrator.connect", return_value=Database()), \
             patch("backend.app.agent_orchestrator.claim_step_execution", return_value="claim-token"), \
             patch("backend.app.agent_orchestrator.release_step_execution_claim"), \
             patch("backend.app.agent_orchestrator.save_step_run", return_value="run-math-1"), \
             patch("backend.app.agent_orchestrator.update_step_run") as update:
            result = execute_step(ExecuteStepIn(
                task_id="task-math-1", step_number=1, session_id="session-math"
            ))
        return result, update

    def test_step_with_unmet_dependencies_is_not_executed(self):
        row = {
            "task": "Проверить зависимости",
            "plan_json": json.dumps({"steps": [{
                "number": 2,
                "description": "Второй шаг",
                "deliverable": "Результат",
                "capability": "mathematical_reasoning",
                "requires_confirmation": False,
                "depends_on": [1],
                "calculation": {"expression": "2 + 2", "variables": {}, "expected": 4},
            }]}),
            "status": "planned",
        }

        class Cursor:
            def fetchone(self):
                return row

            def fetchall(self):
                return []

        class Database:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, *args):
                return Cursor()

        with patch("backend.app.agent_orchestrator.connect", return_value=Database()), \
             patch("backend.app.agent_orchestrator.claim_step_execution", return_value="claim-token"), \
             patch("backend.app.agent_orchestrator.release_step_execution_claim"), \
             patch("backend.app.agent_orchestrator.save_step_run") as save_run:
            with self.assertRaises(Exception) as raised:
                execute_step(ExecuteStepIn(
                    task_id="task-dependency", step_number=2, session_id="session-dependency"
                ))
        self.assertEqual(getattr(raised.exception, "status_code", None), 409)
        save_run.assert_not_called()

    def test_mathematical_step_executes_without_model_provider(self):
        self.assertIn("mathematical_reasoning", DETERMINISTIC_EXECUTABLE_CAPABILITIES)
        result, update = self._execute({
            "expression": "width * height",
            "variables": {"width": 4, "height": 5},
            "expected": 20,
            "tolerance": 1e-9,
        })
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["result"]["value"], 20)
        self.assertTrue(result["result"]["expected_match"])
        self.assertEqual(result["result"]["provider_requests"], 0)
        update.assert_called_once()
        self.assertEqual(update.call_args.args[1], "completed")

    def test_expected_value_mismatch_fails_step(self):
        result, update = self._execute({
            "expression": "2 + 2",
            "variables": {},
            "expected": 5,
            "tolerance": 0,
        })
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["result"]["expected_match"])
        self.assertEqual(update.call_args.args[1], "failed")

    def test_boolean_expression_cannot_be_compared_to_numeric_expected_value(self):
        matched, _ = self._execute({
            "expression": "2 + 2 == 4",
            "variables": {},
            "expected": 1,
            "tolerance": 0,
        })
        mismatched, _ = self._execute({
            "expression": "2 + 2 == 4",
            "variables": {},
            "expected": 2,
            "tolerance": 0,
        })
        self.assertEqual(matched["status"], "failed")
        self.assertEqual(mismatched["status"], "failed")
        self.assertIn("логический результат", matched["result"]["error"].lower())

    def test_unsafe_expression_is_rejected_without_provider_call(self):
        result, update = self._execute({
            "expression": "__import__('os').system('id')",
            "variables": {},
            "expected": None,
            "tolerance": 1e-9,
        })
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["result"]["provider_requests"], 0)
        self.assertEqual(update.call_args.args[1], "failed")


if __name__ == "__main__":
    unittest.main()
