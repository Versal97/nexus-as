import unittest

from backend.app.agent_orchestrator import (
    validate_plan, execution_block_reason, runtime_snapshot, EXECUTABLE_CAPABILITIES,
)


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


if __name__ == "__main__":
    unittest.main()
