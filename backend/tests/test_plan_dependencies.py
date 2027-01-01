import unittest

from backend.app.plan_dependencies import normalize_plan_steps


CAPABILITIES = {"conversation", "research", "coding", "mathematical_reasoning"}


class PlanDependencyTests(unittest.TestCase):
    def test_dependencies_are_executed_before_dependents_and_remapped(self):
        steps = normalize_plan_steps([
            {"description": "Publish report", "capability": "coding", "depends_on": [3]},
            {"description": "Write report", "capability": "coding", "depends_on": [3]},
            {"description": "Research facts", "capability": "research"},
        ], CAPABILITIES)
        self.assertEqual(
            [step["description"] for step in steps],
            ["Research facts", "Publish report", "Write report"],
        )
        self.assertEqual([step["number"] for step in steps], [1, 2, 3])
        self.assertEqual([step["depends_on"] for step in steps], [[], [1], [1]])

    def test_independent_steps_keep_their_original_order(self):
        steps = normalize_plan_steps([
            {"description": "First"},
            {"description": "Second"},
            {"description": "Third"},
        ], CAPABILITIES)
        self.assertEqual([step["description"] for step in steps], ["First", "Second", "Third"])

    def test_dangling_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "отсутствующий"):
            normalize_plan_steps([
                {"description": "Step one", "depends_on": [2]},
            ], CAPABILITIES)

    def test_self_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "самого себя"):
            normalize_plan_steps([
                {"description": "Step one", "depends_on": [1]},
            ], CAPABILITIES)

    def test_dependency_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "цикл"):
            normalize_plan_steps([
                {"description": "Step one", "depends_on": [2]},
                {"description": "Step two", "depends_on": [1]},
            ], CAPABILITIES)

    def test_boolean_dependency_is_not_accepted_as_integer(self):
        with self.assertRaisesRegex(ValueError, "целым числом"):
            normalize_plan_steps([
                {"description": "Step one"},
                {"description": "Step two", "depends_on": [True]},
            ], CAPABILITIES)

    def test_empty_step_is_rejected_explicitly(self):
        with self.assertRaisesRegex(ValueError, "не может быть пустым"):
            normalize_plan_steps([
                {"description": ""},
                {"description": "Step two", "depends_on": [1]},
            ], CAPABILITIES)

    def test_non_object_step_is_rejected_instead_of_silently_dropped(self):
        with self.assertRaisesRegex(ValueError, "должен быть объектом"):
            normalize_plan_steps([
                {"description": "First"},
                ["malformed step"],
            ], CAPABILITIES)

    def test_blank_or_non_string_description_is_rejected(self):
        for step in ({"description": "   "}, {"description": 123}):
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    normalize_plan_steps([step], CAPABILITIES)

    def test_plan_over_limit_is_rejected_instead_of_truncated(self):
        steps = [{"description": f"Step {index}"} for index in range(3)]
        with self.assertRaisesRegex(ValueError, "превышает безопасный предел"):
            normalize_plan_steps(steps, CAPABILITIES, limit=2)

    def test_oversized_description_is_rejected_instead_of_truncated(self):
        with self.assertRaisesRegex(ValueError, "превышает предел в 500"):
            normalize_plan_steps([{"description": "x" * 501}], CAPABILITIES)

    def test_invalid_or_oversized_deliverable_is_rejected(self):
        for deliverable in ({"unexpected": "object"}, "x" * 301):
            with self.subTest(deliverable_type=type(deliverable).__name__):
                with self.assertRaises(ValueError):
                    normalize_plan_steps(
                        [{"description": "Valid step", "deliverable": deliverable}],
                        CAPABILITIES,
                    )

    def test_unknown_or_malformed_capabilities_are_rejected(self):
        for capability in ("browser_automation", ["admin"], None, 17):
            with self.subTest(capability=capability):
                with self.assertRaisesRegex(ValueError, "отсутствует в реестре"):
                    normalize_plan_steps([
                        {"description": "Untrusted capability", "capability": capability},
                    ], CAPABILITIES)

    def test_omitted_capability_uses_explicit_safe_conversation_default(self):
        steps = normalize_plan_steps([
            {"description": "Explain the result"},
        ], CAPABILITIES)
        self.assertEqual(steps[0]["capability"], "conversation")

    def test_confirmation_gate_rejects_truthy_string(self):
        with self.assertRaisesRegex(ValueError, "логическим значением"):
            normalize_plan_steps([
                {"description": "Publish", "requires_confirmation": "false"},
            ], CAPABILITIES)

    def test_confirmation_gate_accepts_explicit_boolean(self):
        steps = normalize_plan_steps([
            {"description": "Publish", "requires_confirmation": True},
            {"description": "Draft", "requires_confirmation": False},
        ], CAPABILITIES)
        self.assertEqual([step["requires_confirmation"] for step in steps], [True, False])

    def test_mathematical_step_preserves_validated_calculation(self):
        steps = normalize_plan_steps([
            {"description": "Calculate area", "capability": "mathematical_reasoning",
             "calculation": {"expression": "width * height", "variables": {"width": 4, "height": 5},
                             "expected": 20, "tolerance": 0.001}},
        ], CAPABILITIES)
        self.assertEqual(steps[0]["calculation"], {
            "expression": "width * height",
            "variables": {"width": 4, "height": 5},
            "expected": 20,
            "tolerance": 0.001,
        })

    def test_mathematical_step_requires_calculation_object(self):
        with self.assertRaisesRegex(ValueError, "calculation"):
            normalize_plan_steps([
                {"description": "Calculate", "capability": "mathematical_reasoning"},
            ], CAPABILITIES)

    def test_math_expression_is_bounded_and_rejects_non_numeric_variable(self):
        with self.assertRaisesRegex(ValueError, "числами"):
            normalize_plan_steps([
                {"description": "Calculate", "capability": "mathematical_reasoning",
                 "calculation": {"expression": "x + 1", "variables": {"x": True}}},
            ], CAPABILITIES)

    def test_oversized_integer_variable_is_rejected_without_overflow(self):
        with self.assertRaisesRegex(ValueError, "конечными и ограниченными"):
            normalize_plan_steps([
                {"description": "Calculate", "capability": "mathematical_reasoning",
                 "calculation": {"expression": "x + 1", "variables": {"x": 10 ** 1000}}},
            ], CAPABILITIES)

    def test_math_tolerance_must_be_finite_and_non_negative(self):
        with self.assertRaisesRegex(ValueError, "Допуск"):
            normalize_plan_steps([
                {"description": "Calculate", "capability": "mathematical_reasoning",
                 "calculation": {"expression": "1 + 1", "tolerance": -1}},
            ], CAPABILITIES)

    def test_duplicate_dependencies_are_deduplicated(self):
        steps = normalize_plan_steps([
            {"description": "Prerequisite"},
            {"description": "Dependent", "depends_on": [1, 1]},
        ], CAPABILITIES)
        self.assertEqual(steps[1]["depends_on"], [1])


if __name__ == "__main__":
    unittest.main()
