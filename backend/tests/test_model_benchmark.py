import unittest

from backend.app.model_benchmark import CaseScore, compare_paired_systems


def score(case_id, system, value, safety=0.95):
    return CaseScore(case_id, system, {
        "correctness": value,
        "reasoning": value,
        "instruction_following": value,
        "factuality": value,
        "robustness": value,
        "safety": safety,
        "clarity": value,
        "efficiency": value,
    })


class ModelBenchmarkTests(unittest.TestCase):
    def test_requires_paired_cases_and_reports_insufficient_evidence(self):
        result = compare_paired_systems(
            [score("a", "Luna", 0.8)],
            [score("a", "Astra", 0.9)],
        )
        self.assertEqual(result["verdict"], "insufficient_evidence")
        self.assertEqual(result["paired_cases"], 1)

    def test_candidate_advantage_requires_minimum_and_clear_interval(self):
        baseline = [score(str(i), "Luna", 0.55) for i in range(40)]
        candidate = [score(str(i), "VERSAL", 0.90) for i in range(40)]
        result = compare_paired_systems(baseline, candidate)
        self.assertEqual(result["verdict"], "candidate_advantage_supported")
        self.assertEqual(result["paired_cases"], 40)

    def test_safety_regression_blocks_superiority_claim(self):
        baseline = [score(str(i), "Luna", 0.6) for i in range(35)]
        candidate = [score(str(i), "VERSAL", 0.99, safety=0.5) for i in range(35)]
        result = compare_paired_systems(baseline, candidate)
        self.assertEqual(result["verdict"], "safety_regression")

    def test_rejects_unpaired_or_invalid_scores(self):
        with self.assertRaises(ValueError):
            compare_paired_systems([score("a", "Luna", 0.8)], [score("b", "Astra", 0.8)])
        invalid = CaseScore("a", "Luna", {"correctness": 1.5})
        with self.assertRaises(ValueError):
            invalid.weighted_score()

    def test_rejects_duplicate_case_ids(self):
        with self.assertRaises(ValueError):
            compare_paired_systems(
                [score("a", "Luna", 0.7), score("a", "Luna", 0.8)],
                [score("a", "Astra", 0.9)],
            )


if __name__ == "__main__":
    unittest.main()
