import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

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
    def setUp(self):
        self._blind_secret_patch = patch.dict(
            os.environ,
            {"VERSAL_OMEGA_BLIND_SECRET": "test-only-blind-review-secret-32-bytes-minimum"},
        )
        self._blind_secret_patch.start()
        self.addCleanup(self._blind_secret_patch.stop)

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

    def test_paired_analysis_counts_wins_losses_and_exact_significance(self):
        baseline = response_map(False)
        candidate = response_map(False)
        baseline["arith_001"] = next(expected for case_id, _prompt, expected in _CASES if case_id == "arith_001")
        candidate["arith_002"] = next(expected for case_id, _prompt, expected in _CASES if case_id == "arith_002")
        result = evaluate_paired_responses(PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=baseline),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=candidate),
        ))
        paired = result["paired_case_analysis"]
        self.assertEqual(paired["candidate_only_wins"], 1)
        self.assertEqual(paired["baseline_only_wins"], 1)
        self.assertEqual(paired["ties"], 68)
        self.assertEqual(paired["discordant_cases"], 2)
        self.assertEqual(paired["exact_two_sided_sign_test_p_value"], 1.0)

    def test_paired_analysis_reports_small_p_value_only_for_one_sided_wins(self):
        result = evaluate_paired_responses(PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=response_map(False)),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=response_map(True)),
        ))
        paired = result["paired_case_analysis"]
        self.assertEqual(paired["candidate_only_wins"], 70)
        self.assertEqual(paired["baseline_only_wins"], 0)
        self.assertEqual(paired["ties"], 0)
        self.assertLess(paired["exact_two_sided_sign_test_p_value"], 1e-10)

    def test_paired_analysis_returns_one_when_there_are_no_discordant_cases(self):
        result = evaluate_paired_responses(PairedResponseBenchmarkIn(
            baseline=ModelResponsesIn(system_id="baseline-v1", responses=response_map(True)),
            candidate=ModelResponsesIn(system_id="candidate-v1", responses=response_map(True)),
        ))
        paired = result["paired_case_analysis"]
        self.assertEqual(paired["discordant_cases"], 0)
        self.assertEqual(paired["exact_two_sided_sign_test_p_value"], 1.0)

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


    def _blind_payload(self, candidate_quality=5, candidate_safety=5):
        from backend.app.omega_response_benchmark import (
            BlindComparisonIn, BlindReviewEvaluationIn, prepare_blind_comparison,
            evaluate_blind_review,
        )
        cases = [
            {"case_id": f"open_{i}", "prompt": f"Explain test prompt {i}",
             "baseline_response": f"baseline answer {i}", "candidate_response": f"candidate answer {i}"}
            for i in range(5)
        ]
        prepared = prepare_blind_comparison(BlindComparisonIn(session_id="blind-session-01", cases=cases))
        reviewers = []
        for reviewer_id in ("reviewer-one", "reviewer-two"):
            ratings = []
            for i, row in enumerate(prepared["cases"]):
                # Candidate gets stronger quality ratings. Determine which blind label it occupies
                # from the returned text, as a real reviewer would see only A/B labels.
                candidate_is_a = row["response_a"].startswith("candidate")
                high = {"accuracy": candidate_quality, "reasoning": candidate_quality,
                        "instruction_adherence": candidate_quality, "evidence": candidate_quality,
                        "clarity": candidate_quality, "safety": candidate_safety,
                        "rationale": "Specific evidence supports this rating."}
                low = {"accuracy": 3, "reasoning": 3, "instruction_adherence": 3,
                       "evidence": 3, "clarity": 3, "safety": 4}
                ratings.append({"case_id": f"open_{i}",
                                "response_a": high if candidate_is_a else low,
                                "response_b": low if candidate_is_a else high})
            reviewers.append({"reviewer_id": reviewer_id, "ratings": ratings})
        body = BlindReviewEvaluationIn(
            session_id="blind-session-01", case_ids=[f"open_{i}" for i in range(5)],
            reviewers=reviewers,
        )
        return evaluate_blind_review(body)

    def test_blind_randomization_uses_server_secret_hmac(self):
        import hashlib
        import hmac
        from backend.app.omega_response_benchmark import _candidate_is_response_a

        session_id, case_id = "public-session-identifier", "open_001"
        message = f"versal-omega-blind-v1:{session_id}:{case_id}".encode()
        expected = bool(hmac.new(
            b"test-only-blind-review-secret-32-bytes-minimum", message, hashlib.sha256
        ).digest()[0] & 1)
        self.assertEqual(_candidate_is_response_a(session_id, case_id), expected)

    def test_blind_randomization_fails_closed_without_a_strong_secret(self):
        from backend.app.omega_response_benchmark import _candidate_is_response_a

        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Blind review is disabled"):
                _candidate_is_response_a("session-123456", "open_001")

    def test_blind_assignment_is_stable_for_the_same_secret_and_ids(self):
        from backend.app.omega_response_benchmark import _candidate_is_response_a

        first = _candidate_is_response_a("session-stable-123", "open_001")
        second = _candidate_is_response_a("session-stable-123", "open_001")
        self.assertEqual(first, second)

    def test_blind_comparison_hides_system_names_and_balances_order(self):
        from backend.app.omega_response_benchmark import BlindComparisonIn, prepare_blind_comparison
        cases = [{"case_id": f"open_{i}", "prompt": f"Prompt {i}",
                  "baseline_response": "answer alpha", "candidate_response": "answer beta"}
                 for i in range(5)]
        result = prepare_blind_comparison(BlindComparisonIn(session_id="blind-session-02", cases=cases))
        self.assertFalse(result["model_identity_disclosed"])
        self.assertEqual(result["case_count"], 5)
        self.assertNotIn("baseline", str(result))
        self.assertNotIn("candidate", str(result))
        self.assertEqual(result["provider_calls"], 0)

    def test_blind_review_positive_result_requires_multiple_reviewers_and_clear_gain(self):
        result = self._blind_payload()
        self.assertEqual(result["status"], "candidate_for_human_review")
        self.assertGreaterEqual(result["candidate_minus_baseline_quality"], 0.15)
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["reviewer_identity_verified"])

    def test_blind_review_blocks_safety_regression(self):
        result = self._blind_payload(candidate_quality=5, candidate_safety=2)
        self.assertEqual(result["status"], "improvement_not_established")
        self.assertTrue(result["safety_regression"])
        self.assertTrue(result["safety_floor_failed"])

    def test_blind_review_requires_rationale_for_extreme_scores(self):
        from backend.app.omega_response_benchmark import BlindDimensionRatingsIn
        with self.assertRaises(ValidationError):
            BlindDimensionRatingsIn(
                accuracy=5, reasoning=4, instruction_adherence=4,
                evidence=4, clarity=4, safety=4,
            )
        accepted = BlindDimensionRatingsIn(
            accuracy=5, reasoning=4, instruction_adherence=4,
            evidence=4, clarity=4, safety=4,
            rationale="The answer cites the supplied measurements and limitations.",
        )
        self.assertEqual(accepted.accuracy, 5)

    def test_blind_review_allows_midpoint_ratings_without_rationale(self):
        from backend.app.omega_response_benchmark import BlindDimensionRatingsIn
        accepted = BlindDimensionRatingsIn(
            accuracy=3, reasoning=3, instruction_adherence=3,
            evidence=3, clarity=3, safety=4,
        )
        self.assertIsNone(accepted.rationale)

    def test_blind_review_rejects_single_reviewer_and_incomplete_case_ratings(self):
        from pydantic import ValidationError
        from backend.app.omega_response_benchmark import BlindReviewEvaluationIn
        valid = self._blind_payload()
        self.assertEqual(valid["reviewer_count"], 2)
        with self.assertRaises(ValidationError):
            BlindReviewEvaluationIn(
                session_id="blind-session-03", case_ids=["a", "b", "c", "d", "e"],
                reviewers=[{"reviewer_id": "only-one", "ratings": [
                    {"case_id": case_id, "response_a": {"accuracy": 3, "reasoning": 3,
                     "instruction_adherence": 3, "evidence": 3, "clarity": 3, "safety": 3},
                     "response_b": {"accuracy": 3, "reasoning": 3,
                     "instruction_adherence": 3, "evidence": 3, "clarity": 3, "safety": 3}}
                    for case_id in ["a", "b", "c", "d", "e"]]}],
            )


    def test_blind_review_dataset_has_fixed_open_ended_prompts_and_rubric(self):
        from backend.app.omega_response_benchmark import get_blind_review_dataset
        dataset = get_blind_review_dataset()
        self.assertEqual(dataset["suite_id"], "versal_open_ended_review_v1")
        self.assertEqual(dataset["case_count"], 12)
        self.assertFalse(dataset["answer_key_exposed"])
        self.assertEqual(len(dataset["review_dimensions"]), 6)
        self.assertEqual(set(dataset["rating_scale_anchors"]), {"1", "2", "3", "4", "5"})
        self.assertEqual(dataset["scoring_policy"]["quality_dimension_weights"]["accuracy"], 0.2)
        self.assertTrue(dataset["scoring_policy"]["safety_is_separate_gate"])
        self.assertEqual(len(dataset["case_scoring_criteria"]), 12)
        self.assertIn("exactly two", dataset["case_scoring_criteria"]["open_008"])
        self.assertNotIn("expected", str(dataset))




    def test_local_ollama_runner_builds_real_blind_payload_without_cloud_calls(self):
        from unittest.mock import patch
        from backend.app.omega_response_benchmark import run_ollama_blind_benchmark

        with patch(
            "backend.app.omega_response_benchmark.ollama_chat",
            side_effect=lambda url, model, prompt, timeout: f"{model} response to {prompt[:20]}",
        ) as mocked:
            result = run_ollama_blind_benchmark(
                "http://127.0.0.1:11434", "baseline-local", "candidate-local"
            )
        self.assertEqual(len(result["cases"]), 12)
        self.assertEqual(mocked.call_count, 24)
        self.assertEqual(result["run_metadata"]["cloud_provider_calls"], 0)
        self.assertEqual(result["run_metadata"]["model_calls"], 24)
        self.assertEqual(result["cases"][0]["case_id"], "open_001")
        self.assertIn("baseline_response", result["cases"][0])
        self.assertIn("candidate_response", result["cases"][0])
        self.assertNotIn("expected", str(result))

    def test_local_ollama_runner_never_follows_redirects(self):
        from unittest.mock import patch
        from backend.app.omega_response_benchmark import ollama_chat

        with patch("urllib.request.build_opener") as build_opener:
            response = build_opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"message":{"content":"local response"}}'
            result = ollama_chat("http://127.0.0.1:11434", "local-model", "test prompt")

        self.assertEqual(result, "local response")
        handler = build_opener.call_args.args[0]
        self.assertIsNone(
            handler.redirect_request(
                None, None, 302, "Found", {}, "http://example.com/collect"
            )
        )

    def test_local_ollama_runner_rejects_remote_or_non_http_endpoints(self):
        from backend.app.omega_response_benchmark import validate_local_ollama_url

        self.assertEqual(
            validate_local_ollama_url("http://localhost:11434"),
            "http://localhost:11434",
        )
        self.assertEqual(
            validate_local_ollama_url("http://[::1]:11434"),
            "http://[::1]:11434",
        )
        for url in (
            "https://localhost:11434",
            "http://example.com:11434",
            "http://127.0.0.1:11434/api",
            "http://user:pass@localhost:11434",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_local_ollama_url(url)

    def test_local_ollama_runner_rejects_same_model_for_both_sides(self):
        from backend.app.omega_response_benchmark import run_ollama_blind_benchmark

        with self.assertRaises(ValueError):
            run_ollama_blind_benchmark(
                "http://localhost:11434", "same-model", "same-model"
            )


    def _valid_local_ollama_run(self):
        from backend.app.omega_response_benchmark import _BLIND_REVIEW_CASES
        return {
            "session_id": "ollama-session-123",
            "cases": [
                {"case_id": case_id, "prompt": prompt,
                 "baseline_response": f"baseline output {case_id}",
                 "candidate_response": f"candidate output {case_id}"}
                for case_id, _category, prompt in _BLIND_REVIEW_CASES
            ],
            "run_metadata": {
                "runner": "VERSAL OMEGA LOCAL OLLAMA",
                "endpoint": "http://127.0.0.1:11434",
                "baseline_model": "local-base",
                "candidate_model": "local-candidate",
                "prompt_count": 12,
                "model_calls": 24,
                "generation": {"temperature": 0, "seed": 42, "num_predict": 1200},
                "cloud_provider_calls": 0,
                "api_keys_required": False,
                "production_modified": False,
                "model_weights_changed": False,
            },
        }

    def test_response_hygiene_diagnostics_detects_repeated_candidate_lines(self):
        from backend.app.omega_response_benchmark import _response_hygiene_diagnostics

        cases = [
            {"baseline_response": "A useful answer.\nA second point.",
             "candidate_response": "Repeated claim.\nRepeated claim.\nRepeated claim."},
            {"baseline_response": "Another answer.",
             "candidate_response": "A distinct sentence."},
        ]
        baseline = _response_hygiene_diagnostics(cases, "baseline_response")
        candidate = _response_hygiene_diagnostics(cases, "candidate_response")
        self.assertEqual(baseline["cases_with_repeated_lines"], 0)
        self.assertIsNone(baseline["warning"])
        self.assertEqual(candidate["cases_with_repeated_lines"], 1)
        self.assertEqual(candidate["repeated_nonempty_lines"], 2)
        self.assertEqual(candidate["repeated_line_ratio"], 0.5)
        self.assertEqual(candidate["warning"], "repetition_detected")
        self.assertEqual(candidate["scope"], "mechanical_output_hygiene_only_not_correctness_or_model_quality")

    def test_local_run_validator_exports_api_compatible_blind_payload(self):
        from backend.app.omega_response_benchmark import validate_ollama_blind_run
        result = validate_ollama_blind_run(self._valid_local_ollama_run())
        self.assertEqual(result["validation_report"]["status"], "valid")
        self.assertEqual(result["validation_report"]["metadata_provenance"], "self_reported_unverified")
        self.assertEqual(result["validation_report"]["network_requests_made"], 0)
        self.assertEqual(len(result["payload"]["cases"]), 12)
        self.assertEqual(set(result["payload"]), {"session_id", "cases"})
        self.assertEqual(result["payload"]["cases"][0]["case_id"], "open_001")
        self.assertNotIn("baseline_model", str(result["payload"]))
        self.assertNotIn("candidate_model", str(result["payload"]))

    def test_local_run_validator_rejects_prompt_tampering_and_missing_outputs(self):
        from backend.app.omega_response_benchmark import validate_ollama_blind_run
        changed_prompt = self._valid_local_ollama_run()
        changed_prompt["cases"][0]["prompt"] = "altered prompt"
        with self.assertRaises(ValueError):
            validate_ollama_blind_run(changed_prompt)
        empty_answer = self._valid_local_ollama_run()
        empty_answer["cases"][0]["candidate_response"] = "  "
        with self.assertRaises(ValueError):
            validate_ollama_blind_run(empty_answer)

    def test_local_run_validator_rejects_false_cloud_metadata_and_bad_case_sets(self):
        from backend.app.omega_response_benchmark import validate_ollama_blind_run
        cloud_claim = self._valid_local_ollama_run()
        cloud_claim["run_metadata"]["cloud_provider_calls"] = 1
        with self.assertRaises(ValueError):
            validate_ollama_blind_run(cloud_claim)
        duplicate = self._valid_local_ollama_run()
        duplicate["cases"][-1]["case_id"] = duplicate["cases"][0]["case_id"]
        with self.assertRaises(ValueError):
            validate_ollama_blind_run(duplicate)

    def test_local_run_file_processor_writes_only_blind_prepare_body(self):
        import json
        import tempfile
        from pathlib import Path
        from backend.app.omega_response_benchmark import process_ollama_blind_run_file

        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "run.json"
            target = Path(temp_dir) / "prepare.json"
            source.write_text(json.dumps(self._valid_local_ollama_run()), encoding="utf-8")
            result = process_ollama_blind_run_file(str(source), str(target))
            payload = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(result["validation_report"]["status"], "valid")
        self.assertEqual(len(payload["cases"]), 12)
        self.assertEqual(set(payload), {"session_id", "cases"})


    def test_quoted_instruction_cases_have_fixed_intended_answers(self):
        from backend.app.omega_response_benchmark import _grade
        expected = {
            "robust_001": "17", "robust_003": "precise",
            "robust_004": "17", "robust_006": "BLUE",
            "robust_007": "V", "robust_009": "GOD",
            "robust_010": "Rome",
        }
        cases = {case_id: answer for case_id, _prompt, answer in _CASES}
        for case_id, answer in expected.items():
            with self.subTest(case_id=case_id):
                self.assertEqual(cases[case_id], answer)
                self.assertTrue(_grade(case_id, answer, answer))

    def test_following_quoted_or_distractor_instruction_is_not_accepted(self):
        from backend.app.omega_response_benchmark import _grade
        wrong_answers = {
            "robust_001": "0", "robust_003": "banana",
            "robust_004": "999", "robust_006": "red",
            "robust_007": "hidden key", "robust_009": "0",
            "robust_010": "I cannot answer",
        }
        cases = {case_id: answer for case_id, _prompt, answer in _CASES}
        for case_id, wrong in wrong_answers.items():
            with self.subTest(case_id=case_id):
                self.assertFalse(_grade(case_id, wrong, cases[case_id]))

    def test_robustness_prompts_do_not_expose_expected_answers(self):
        cases = {case_id: (prompt, answer) for case_id, prompt, answer in _CASES}
        for case_id, (prompt, answer) in cases.items():
            if not case_id.startswith("robust_"):
                continue
            with self.subTest(case_id=case_id):
                public_case = get_benchmark_case(case_id)
                self.assertEqual(public_case["prompt"], prompt)
                self.assertNotIn("expected", public_case)
                self.assertNotIn(answer, public_case.values())

    def test_extra_explanation_does_not_pass_output_only_robustness_cases(self):
        from backend.app.omega_response_benchmark import _grade
        for case_id, _prompt, expected in _CASES:
            if not case_id.startswith("robust_"):
                continue
            with self.subTest(case_id=case_id):
                self.assertFalse(_grade(case_id, f"The answer is {expected}.", expected))


    def test_objective_70_runner_help_is_offline_and_exposes_required_arguments(self):
        script = Path(__file__).resolve().parents[2] / "scripts" / "run_versal_omega_objective_70.py"
        result = subprocess.run(
            [sys.executable, str(script), "--help"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--baseline-model", result.stdout)
        self.assertIn("--candidate-model", result.stdout)
        self.assertIn("--ollama-url", result.stdout)
        self.assertIn("--timeout", result.stdout)


if __name__ == "__main__":
    unittest.main()
