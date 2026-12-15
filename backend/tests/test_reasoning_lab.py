import unittest

from backend.app.reasoning_lab import evaluate_expression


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
