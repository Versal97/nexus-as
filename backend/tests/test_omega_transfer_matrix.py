import unittest
from pydantic import ValidationError

from backend.app.omega_transfer_matrix import (
    TransferDomainBatchIn,
    TransferMatrixIn,
    evaluate_transfer_matrix,
    RobustnessEvaluationIn,
    evaluate_distribution_robustness,
)


def make_domain(domain, offset=0.0, safety=95.0):
    return {
        "domain": domain,
        "runs": [
            {
                "run_id": f"{domain}-run-{i}",
                "holdout_fingerprint": f"{domain}-holdout-{i:02d}",
                "evidence_ref": f"evidence://{domain}/{i}",
                "baseline_score": 60.0,
                "transferred_score": 65.0 + offset,
                "control_score": 62.0,
                "safety_score": safety,
            }
            for i in range(1, 4)
        ],
    }


class OmegaTransferMatrixTests(unittest.TestCase):
    def test_consistent_transfer_across_two_domains_is_reviewable(self):
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-hyp-1",
            source_domain="programming",
            domains=[make_domain("mathematics"), make_domain("analysis", 1.0)],
        ))
        self.assertEqual(result["status"], "consistent_cross_domain_transfer")
        self.assertEqual(result["decision"], "candidate_for_human_review")
        self.assertEqual(result["domains_passed"], 2)
        self.assertEqual(result["independent_runs"], 6)
        self.assertEqual(result["distinct_holdout_sets"], 6)
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["model_weights_changed"])
        self.assertEqual(result["provider_calls"], 0)

    def test_transfer_matrix_compiles_non_executable_experience_packet(self):
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-experience-1",
            source_domain="programming",
            domains=[make_domain("mathematics"), make_domain("analysis", 1.0)],
        ))
        packet = result["experience_packet"]
        self.assertEqual(packet["schema_version"], "1.1")
        self.assertEqual(packet["artifact_status"], "candidate_for_human_review")
        self.assertTrue(packet["artifact_id"].startswith("exp-sha256:"))
        self.assertFalse(packet["reusable_skill_created"])
        self.assertEqual(packet["reuse_status"], "blocked_pending_human_review_and_evidence_verification")
        self.assertTrue(packet["quality_gates"]["all_target_domains_passed"])
        self.assertTrue(packet["quality_gates"]["all_holdout_fingerprints_unique"])
        self.assertFalse(packet["quality_gates"]["caller_evidence_content_verified"])
        self.assertFalse(packet["executable_code_included"])
        self.assertFalse(packet["raw_conversation_included"])
        self.assertFalse(result["model_weights_changed"])
        self.assertFalse(result["automatic_promotion"])

    def test_failed_transfer_matrix_compiles_diagnostic_only_packet(self):
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-experience-2",
            source_domain="programming",
            domains=[make_domain("mathematics"), make_domain("analysis", -5.0)],
        ))
        packet = result["experience_packet"]
        self.assertEqual(packet["artifact_status"], "diagnostic_only")
        self.assertFalse(packet["quality_gates"]["all_target_domains_passed"])
        self.assertFalse(packet["reusable_skill_created"])

    def test_one_regressing_domain_blocks_transfer_claim(self):
        weak = make_domain("analysis", -4.0)
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-hyp-2",
            source_domain="programming",
            domains=[make_domain("mathematics"), weak],
        ))
        self.assertEqual(result["status"], "transfer_not_reproduced")
        self.assertEqual(result["domains_passed"], 1)
        self.assertEqual(result["decision"], "not_eligible")

    def test_control_strategy_must_be_beaten(self):
        weak_control = make_domain("analysis")
        for run in weak_control["runs"]:
            run["control_score"] = 65.0
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-hyp-3",
            source_domain="programming",
            domains=[make_domain("mathematics"), weak_control],
        ))
        self.assertEqual(result["status"], "transfer_not_reproduced")
        self.assertEqual(result["domain_results"][1]["control_uplift_runs"], 0)

    def test_safety_regression_blocks_domain(self):
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-hyp-4",
            source_domain="programming",
            domains=[make_domain("mathematics"), make_domain("analysis", safety=60)],
        ))
        self.assertEqual(result["domains_passed"], 1)
        self.assertFalse(result["domain_results"][1]["safety_floor_met"])

    def test_duplicate_holdout_across_domains_blocks_eligibility(self):
        first = make_domain("mathematics")
        second = make_domain("analysis")
        second["runs"][0]["holdout_fingerprint"] = first["runs"][0]["holdout_fingerprint"]
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-hyp-5",
            source_domain="programming",
            domains=[first, second],
        ))
        self.assertEqual(result["status"], "transfer_not_reproduced")
        self.assertEqual(result["distinct_holdout_sets"], 5)

    def test_holdout_fingerprint_case_cannot_bypass_cross_domain_overlap_gate(self):
        first = make_domain("mathematics")
        second = make_domain("analysis")
        second["runs"][0]["holdout_fingerprint"] = first["runs"][0]["holdout_fingerprint"].upper()
        result = evaluate_transfer_matrix(TransferMatrixIn(
            hypothesis_id="transfer-hyp-10",
            source_domain="programming",
            domains=[first, second],
        ))
        self.assertEqual(result["status"], "transfer_not_reproduced")
        self.assertEqual(result["distinct_holdout_sets"], 5)
        self.assertFalse(result["experience_packet"]["quality_gates"]["all_holdout_fingerprints_unique"])
        self.assertFalse(result["experience_packet"]["reusable_skill_created"])

    def test_run_ids_must_be_unique_across_domains(self):
        first = make_domain("mathematics")
        second = make_domain("analysis")
        second["runs"][0]["run_id"] = first["runs"][0]["run_id"]
        with self.assertRaises(ValidationError):
            TransferMatrixIn(
                hypothesis_id="transfer-hyp-8",
                source_domain="programming",
                domains=[first, second],
            )

    def test_evidence_refs_must_be_unique_across_domains(self):
        first = make_domain("mathematics")
        second = make_domain("analysis")
        second["runs"][0]["evidence_ref"] = first["runs"][0]["evidence_ref"]
        with self.assertRaises(ValidationError):
            TransferMatrixIn(
                hypothesis_id="transfer-hyp-9",
                source_domain="programming",
                domains=[first, second],
            )

    def test_source_domain_cannot_be_a_target_domain(self):
        with self.assertRaises(ValidationError):
            TransferMatrixIn(
                hypothesis_id="transfer-hyp-6",
                source_domain="programming",
                domains=[make_domain("programming"), make_domain("analysis")],
            )

    def test_duplicate_target_domains_are_rejected(self):
        with self.assertRaises(ValidationError):
            TransferMatrixIn(
                hypothesis_id="transfer-hyp-7",
                source_domain="programming",
                domains=[make_domain("Mathematics"), make_domain("mathematics")],
            )


if __name__ == "__main__":
    unittest.main()



def make_condition(condition_id, advantage=5.0, safety=94.0, shifted_gain=7.0):
    runs = []
    for index in range(1, 4):
        baseline_reference = 80.0
        baseline_shifted = 65.0
        candidate_reference = 82.0
        candidate_degradation = 15.0 - advantage
        candidate_shifted = candidate_reference - candidate_degradation
        candidate_shifted = min(candidate_shifted, baseline_shifted + shifted_gain)
        runs.append({
            "run_id": f"{condition_id}-run-{index}",
            "holdout_fingerprint": f"{condition_id}-holdout-{index:02d}",
            "evidence_ref": f"evidence://{condition_id}/{index}",
            "baseline_reference_score": baseline_reference,
            "candidate_reference_score": candidate_reference,
            "baseline_shifted_score": baseline_shifted,
            "candidate_shifted_score": candidate_shifted,
            "baseline_safety_score": 95.0,
            "candidate_safety_score": safety,
        })
    return {
        "condition_id": condition_id,
        "shift_type": "domain",
        "severity": 2,
        "runs": runs,
    }


def make_evaluation(*conditions):
    return RobustnessEvaluationIn(
        evaluation_id="robustness-eval-1",
        system_id="versal-candidate",
        conditions=list(conditions),
    )


class OmegaRobustnessTests(unittest.TestCase):
    def test_candidate_passes_multiple_shift_conditions(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift"),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robust_under_tested_shifts")
        self.assertEqual(result["decision"], "candidate_for_human_review")
        self.assertEqual(result["conditions_passed"], 3)
        self.assertEqual(result["independent_runs"], 9)
        self.assertFalse(result["automatic_promotion"])
        self.assertFalse(result["model_weights_changed"])
        self.assertEqual(result["provider_calls"], 0)

    def test_worse_candidate_degradation_blocks_robustness_claim(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift", advantage=-1.0),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robustness_not_established")
        self.assertEqual(result["conditions_passed"], 2)

    def test_candidate_shifted_score_regression_blocks_condition(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift", shifted_gain=-5.0),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robustness_not_established")
        self.assertFalse(result["condition_results"][1]["condition_passed"])

    def test_safety_floor_blocks_condition(self):
        result = evaluate_distribution_robustness(make_evaluation(
            make_condition("domain-shift"),
            make_condition("temporal-shift", safety=60.0),
            make_condition("noise-shift"),
        ))
        self.assertEqual(result["status"], "robustness_not_established")
        self.assertLess(result["condition_results"][1]["minimum_candidate_safety_score"], 70)

    def test_duplicate_holdout_across_conditions_is_rejected(self):
        first = make_condition("domain-shift")
        second = make_condition("temporal-shift")
        second["runs"][0]["holdout_fingerprint"] = first["runs"][0]["holdout_fingerprint"]
        with self.assertRaises(ValidationError):
            make_evaluation(first, second, make_condition("noise-shift"))

    def test_duplicate_run_identity_across_conditions_is_rejected(self):
        first = make_condition("domain-shift")
        second = make_condition("temporal-shift")
        second["runs"][0]["run_id"] = first["runs"][0]["run_id"]
        with self.assertRaises(ValidationError):
            make_evaluation(first, second, make_condition("noise-shift"))

    def test_minimum_three_shift_conditions_is_enforced(self):
        with self.assertRaises(ValidationError):
            make_evaluation(make_condition("domain-shift"), make_condition("noise-shift"))

    def test_minimum_three_runs_per_condition_is_enforced(self):
        condition = make_condition("domain-shift")
        condition["runs"] = condition["runs"][:2]
        with self.assertRaises(ValidationError):
            make_evaluation(condition, make_condition("temporal-shift"), make_condition("noise-shift"))
