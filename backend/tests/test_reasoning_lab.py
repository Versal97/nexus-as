import unittest

from backend.app.reasoning_lab import ExpressionIn, evaluate_expression


class MathematicalReasoningTests(unittest.TestCase):
    def test_arithmetic_and_variables(self):
        self.assertEqual(evaluate_expression("(revenue-cost)/units", {
            "revenue": 120, "cost": 30, "units": 3,
        }), 30)

    def test_functions_and_constants(self):
        self.assertAlmostEqual(evaluate_expression("sqrt(81) + sin(pi/2)", {}), 10)

    def test_comparisons_and_boolean_logic(self):
        self.assertTrue(evaluate_expression("margin >= 20 and units > 0", {
            "margin": 25, "units": 4,
        }))

    def test_boolean_operators_short_circuit(self):
        self.assertFalse(evaluate_expression("(1 > 2) and (1 / 0 > 0)", {}))
        self.assertTrue(evaluate_expression("(1 > 0) or (1 / 0 > 0)", {}))

    def test_boolean_expected_values_are_not_coerced_to_numbers(self):
        with self.assertRaises(ValueError):
            ExpressionIn(expression="1 + 1", expected=True)

    def test_non_finite_expected_values_are_rejected(self):
        with self.assertRaises(ValueError):
            ExpressionIn(expression="1 + 1", expected=float("inf"))

    def test_boolean_results_cannot_be_used_as_numeric_operands(self):
        for expression in (
            "(1 < 2) + 1",
            "(1 < 2) * 10",
            "abs(1 < 2)",
            "-(1 < 2)",
            "(1 < 2) ** 2",
        ):
            with self.subTest(expression=expression):
                with self.assertRaisesRegex(ValueError, "Логическое значение"):
                    evaluate_expression(expression, {})

    def test_boolean_logic_from_numeric_comparisons_remains_supported(self):
        self.assertTrue(evaluate_expression("(3 > 2) and (5 < 8)", {}))
        self.assertFalse(evaluate_expression("not (3 > 2)", {}))
        with self.assertRaisesRegex(ValueError, "Логическая операция"):
            evaluate_expression("1 and (2 > 1)", {})

    def test_unknown_names_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Неизвестная переменная"):
            evaluate_expression("secret + 1", {})

    def test_code_execution_constructs_are_rejected(self):
        for expression in ("__import__('os')", "x.__class__", "[1, 2][0]", "lambda: 1"):
            with self.subTest(expression=expression):
                with self.assertRaises(ValueError):
                    evaluate_expression(expression, {"x": 1})

    def test_division_by_zero_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_expression("1 / 0", {})

    def test_exponent_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "Степень"):
            evaluate_expression("2 ** 100", {})

    def test_non_finite_results_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_expression("1e99 * 1e99", {})


if __name__ == "__main__":
    unittest.main()
