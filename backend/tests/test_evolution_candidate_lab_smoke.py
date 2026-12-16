"""Temporary regression probe for the VERSAL isolated candidate lab."""
import unittest


class CandidateLabSmokeTests(unittest.TestCase):
    def test_candidate_runner_executes_python_tests(self):
        self.assertEqual(2 + 2, 4)


if __name__ == "__main__":
    unittest.main()
