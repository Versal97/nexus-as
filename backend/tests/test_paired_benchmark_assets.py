import unittest
from pathlib import Path

from backend.benchmarks.run_paired import load_cases


class PairedBenchmarkAssetTests(unittest.TestCase):
    def test_luna_astra_v1_contains_30_unique_valid_cases(self):
        path = Path(__file__).resolve().parents[1] / "benchmarks" / "luna_astra_v1.jsonl"
        cases = load_cases(path)
        self.assertEqual(len(cases), 30)
        self.assertEqual(len({case["id"] for case in cases}), 30)
        self.assertTrue(all(case["prompt"].strip() and case["category"].strip() for case in cases))


if __name__ == "__main__":
    unittest.main()
