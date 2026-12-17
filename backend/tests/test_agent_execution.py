import unittest

from backend.app.agent_execution import final_task_status, select_executable_steps, workspace_path_for_step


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

    def test_task_ledger_closes_only_after_terminal_execution(self):
        self.assertEqual(final_task_status(2, 2, 0), "completed")
        self.assertEqual(final_task_status(1, 2, 0), "failed")
        self.assertEqual(final_task_status(0, 0, 2), "planned")
        self.assertEqual(final_task_status(1, 1, 1), "failed")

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
