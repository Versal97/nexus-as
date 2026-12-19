import unittest

from backend.app.engineering_workbench import EngineeringDesignIn, build_engineering_design


class EngineeringWorkbenchTests(unittest.TestCase):
    def test_builds_auditable_plan_without_side_effects(self):
        body = EngineeringDesignIn(
            problem="Добавить безопасный API для управления инженерными задачами.",
            objectives=["Создать план", "Создать план"],
            constraints=["Не менять production без согласования"],
        )
        result = build_engineering_design(body)
        self.assertEqual(result["status"], "plan_generated")
        self.assertEqual(len(result["objectives"]), 1)
        self.assertEqual([p["id"] for p in result["phases"]],
                         ["requirements", "design", "implementation", "verification"])
        self.assertFalse(result["governance"]["code_execution"])
        self.assertFalse(result["governance"]["production_changes"])
        self.assertGreaterEqual(len(result["acceptance_criteria"]), 3)

    def test_detects_security_and_data_risks(self):
        body = EngineeringDesignIn(
            problem="Изменить авторизацию, токены и миграцию базы данных.",
            constraints=["Сохранить данные пользователей"],
        )
        categories = {risk["category"] for risk in build_engineering_design(body)["risk_register"]}
        self.assertIn("security", categories)
        self.assertIn("data_integrity", categories)

    def test_rejects_short_problem(self):
        with self.assertRaises(ValueError):
            EngineeringDesignIn(problem="Сделать лучше")

    def test_rejects_oversized_constraint(self):
        with self.assertRaises(ValueError):
            EngineeringDesignIn(problem="Достаточно подробная инженерная задача.", constraints=["x" * 501])

    def test_status_and_limits_are_bounded(self):
        body = EngineeringDesignIn(problem="Спроектировать безопасное обновление API сервиса.")
        result = build_engineering_design(body)
        self.assertEqual(result["governance"]["provider_requests"], 0)
        self.assertEqual(result["governance"]["external_side_effects"], False)


if __name__ == "__main__":
    unittest.main()
