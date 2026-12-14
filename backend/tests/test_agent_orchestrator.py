import unittest

from backend.app.agent_orchestrator import validate_plan, execution_block_reason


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
        self.assertIn("не подключён", execution_block_reason({"capability": "coding"}))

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
