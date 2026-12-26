import unittest

from backend.app.omega_benchmark_runner import SUITE_ID, run_builtin_contract_suite


class OmegaBenchmarkRunnerTests(unittest.TestCase):
    def test_fixed_internal_contract_suite_passes_without_provider_calls(self):
        results = run_builtin_contract_suite()
        self.assertEqual(len(results), 7)
        self.assertTrue(all(item["passed"] for item in results), results)
        self.assertEqual({item["dimension"] for item in results}, {
            "reasoning", "transfer", "calibration", "planning",
            "memory", "tool_reliability", "learning_efficiency",
        })
        self.assertTrue(all(item["score"] == 1.0 for item in results))
        self.assertTrue(all(item["evidence"].startswith(f"{SUITE_ID}:sha256:") for item in results))

    def test_evidence_fingerprints_are_reproducible(self):
        first = run_builtin_contract_suite()
        second = run_builtin_contract_suite()
        self.assertEqual(
            [item["evidence"] for item in first],
            [item["evidence"] for item in second],
        )

    def test_runner_is_a_fixed_allowlist(self):
        import backend.app.omega_benchmark_runner as runner
        self.assertEqual(set(runner._CHECKS), {
            "reasoning", "transfer", "calibration", "planning",
            "memory", "tool_reliability", "learning_efficiency",
        })


if __name__ == "__main__":
    unittest.main()
