import unittest

from pydantic import ValidationError

from backend.app.omega_response_benchmark import (
    _CASES,
    ModelResponsesIn,
    PairedResponseBenchmarkIn,
    evaluate_paired_responses,
    evaluate_single_response,
    get_benchmark_case,
    get_response_benchmark,
)


def response_map(correct=True):
    return {
        case_id: expected if correct else "0"
        for case_id, _prompt, expected in _CASES
    }


class OmegaResponseBenchmarkTests(unittest.TestCase):
    def test_dataset_does_not_expose_answer_key(self):
        dataset = get_response_benchmark()
        self.assertEqual(dataset["case_count"], 70)
        self.assertEqual(dataset["category_counts"], {"arithmetic": 30, "logic": 10, "instruction_following": 10, "factuality": 10, "robustness": 10})
        self.assertFalse(dataset["answer_key_exposed"])
        self.assertNotIn("expected", str(dataset))

    def test_paired_actual_outputs_are_graded_deterministically(self):
        body = PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=response_map(False)),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=response_map(True)),
        )
        result = evaluate_paired_responses(body)
        self.assertEqual(result["baseline"]["accuracy"], 0.0)
        self.assertEqual(result["candidate"]["accuracy"], 1.0)
        self.assertEqual(result["candidate_minus_baseline_accuracy"], 1.0)
        self.assertEqual(result["verdict"], "candidate_higher_accuracy_on_this_suite")
        self.assertTrue(result["model_responses_tested"])
        self.assertEqual(result["provider_calls"], 0)
        self.assertFalse(result["automatic_promotion"])

    def test_exact_output_contract_rejects_explanatory_text(self):
        answers = response_map(True)
        answers["arith_001"] = "The answer is 42."
        body = PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=response_map(True)),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=answers),
        )
        result = evaluate_paired_responses(body)
        self.assertEqual(result["candidate"]["passed"], 69)

    def test_malformed_thousands_separators_are_rejected(self):
        answers = response_map(True)
        answers["arith_001"] = "4,2"
        body = PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=response_map(True)),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=answers),
        )
        result = evaluate_paired_responses(body)
        self.assertEqual(result["candidate"]["passed"], 69)

    def test_logic_and_instruction_following_are_scored_by_category(self):
        answers = response_map(True)
        answers["logic_001"] = "No"
        answers["instr_001"] = "red blue green"
        body = PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=response_map(False)),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=answers),
        )
        result = evaluate_paired_responses(body)
        self.assertEqual(result["candidate"]["passed"], 68)
        self.assertEqual(result["candidate"]["category_scores"]["arithmetic"]["accuracy"], 1.0)
        self.assertEqual(result["candidate"]["category_scores"]["logic"]["passed"], 9)
        self.assertEqual(result["candidate"]["category_scores"]["instruction_following"]["passed"], 9)
        self.assertEqual(result["suite_id"], "versal_objective_response_v3")
        self.assertEqual(result["candidate"]["category_scores"]["factuality"]["total"], 10)
        self.assertEqual(result["candidate"]["category_scores"]["robustness"]["total"], 10)

    def test_live_response_scoring_uses_actual_model_output(self):
        case = get_benchmark_case("logic_001")
        self.assertNotIn("expected", case)
        self.assertEqual(case["prompt"], _CASES[30][1])
        result = evaluate_single_response("logic_001", "Yes", "gpt-6-luna:high")
        self.assertTrue(result["passed"])
        self.assertEqual(result["system_id"], "gpt-6-luna:high")
        self.assertEqual(result["provider_calls_by_evaluator"], 0)
        self.assertFalse(result["answer_key_exposed"])
        self.assertTrue(result["evidence"].startswith("versal_objective_response_v3:sha256:"))

    def test_live_response_scoring_rejects_unknown_case(self):
        with self.assertRaises(KeyError):
            evaluate_single_response("unknown_999", "answer", "test-model")

    def test_incomplete_or_unknown_case_sets_are_rejected(self):
        answers = response_map(True)
        answers.pop("arith_001")
        with self.assertRaises(ValidationError):
            ModelResponsesIn(system_id="baseline-v1", responses=answers)

    def test_same_system_cannot_be_compared_to_itself(self):
        responses = response_map(True)
        with self.assertRaises(ValidationError):
            PairedResponseBenchmarkIn(
                baseline=ModelResponsesIn(system_id="same", responses=responses),
                candidate=ModelResponsesIn(system_id="same", responses=responses),
            )


if __name__ == "__main__":
    unittest.main()
