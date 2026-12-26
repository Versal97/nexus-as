"""Regression tests for the public benchmark's blind A/B assignment."""

from pathlib import Path
import ast
import unittest


RUNNER = Path(__file__).resolve().parents[1] / "benchmarks" / "run_paired.py"


class BlindAssignmentSecurityTests(unittest.TestCase):
    def test_assignment_uses_os_backed_cryptographic_randomness(self):
        source = RUNNER.read_text(encoding="utf-8")
        tree = ast.parse(source)
        calls = {
            node.func.attr
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        }
        imports = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        self.assertIn("secrets", imports)
        self.assertIn("SystemRandom", calls)
        self.assertNotIn("random", imports)
        self.assertNotIn("Random", calls)

    def test_public_runner_has_no_reproducible_assignment_seed(self):
        source = RUNNER.read_text(encoding="utf-8")
        self.assertNotIn('"--seed"', source)
        self.assertNotIn('"seed": args.seed', source)
        self.assertNotIn("random.Random(", source)


if __name__ == "__main__":
    unittest.main()
