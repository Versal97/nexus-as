import unittest

from backend.app.local_math_audit import audit_arithmetic_text


class LocalMathAuditTests(unittest.TestCase):
    def test_detects_incorrect_arithmetic(self):
        report = audit_arithmetic_text("2 + 2 = 5")
        self.assertEqual(report["status"], "issues_detected")
        self.assertEqual(report["mismatches"][0]["left_value"], 4)
        self.assertEqual(report["mismatches"][0]["right_value"], 5)
        self.assertEqual(report["provider_requests"], 0)

    def test_accepts_correct_equations(self):
        report = audit_arithmetic_text("2 + 2 = 4\\n(8 / 2) = 4")
        self.assertEqual(report["status"], "clear")
        self.assertEqual(report["matched"], 2)

    def test_ignores_prose_and_non_numeric_equations(self):
        report = audit_arithmetic_text("The answer is 2 + 2 = 4\\nx = 5")
        self.assertEqual(report["status"], "no_equations_found")

    def test_rejects_unsafe_expression_without_execution(self):
        report = audit_arithmetic_text("__import__('os').system('id') = 0")
        self.assertEqual(report["status"], "no_equations_found")
        self.assertFalse(report["answer_modified"])

    def test_bounds_lines_and_reports_truncation(self):
        report = audit_arithmetic_text("\\n".join(["1 + 1 = 2"] * 31))
        self.assertEqual(report["equations_checked"], 30)
        self.assertEqual(report["lines_examined"], 30)
        self.assertTrue(report["lines_truncated"])

    def test_bounds_total_input_size(self):
        report = audit_arithmetic_text(("x" * 12000) + "\\n2 + 2 = 4")
        self.assertTrue(report["input_truncated"])
        self.assertEqual(report["equations_checked"], 0)
        self.assertEqual(report["provider_requests"], 0)

    def test_relative_tolerance_is_symmetric(self):
        report = audit_arithmetic_text("1000000000 + 1 = 1000000000")
        self.assertEqual(report["status"], "clear")

    def test_reports_limits_and_has_no_side_effects(self):
        report = audit_arithmetic_text("2 + 2 = 4")
        self.assertEqual(report["version"], "1.1.0")
        self.assertFalse(report["memory_write"])
        self.assertFalse(report["answer_modified"])
        self.assertIn("12 000", report["limitations"][-1])


if __name__ == "__main__":
    unittest.main()
