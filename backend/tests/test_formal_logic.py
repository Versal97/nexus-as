import unittest

from backend.app.formal_logic import check_entailment


class FormalLogicTests(unittest.TestCase):
    def test_valid_modus_ponens(self):
        result = check_entailment(["implies(P, Q)", "P"], "Q")
        self.assertEqual(result["verdict"], "entailed")
        self.assertTrue(result["entails"])
        self.assertIsNone(result["counterexample"])

    def test_invalid_inference_returns_counterexample(self):
        result = check_entailment(["implies(P, Q)"], "P")
        self.assertEqual(result["verdict"], "not_entailed")
        self.assertEqual(result["counterexample"], {"P": False, "Q": False})

    def test_inconsistent_premises_are_not_vacuous_proof(self):
        result = check_entailment(["P", "not P"], "Q")
        self.assertEqual(result["verdict"], "inconsistent_premises")
        self.assertFalse(result["entails"])

    def test_iff_and_boolean_operators(self):
        result = check_entailment(["iff(P, Q)", "P and R"], "Q and R")
        self.assertTrue(result["entails"])

    def test_rejects_code_execution(self):
        for formula in ["__import__('os')", "P.__class__", "[P]"]:
            with self.subTest(formula=formula):
                with self.assertRaises(ValueError):
                    check_entailment(["P"], formula)

    def test_atom_limit(self):
        premises = [" and ".join(f"P{i}" for i in range(13))]
        with self.assertRaisesRegex(ValueError, "[Сс]лишком много"):
            check_entailment(premises, "P0")


if __name__ == "__main__":
    unittest.main()
