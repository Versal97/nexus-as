import unittest
from pydantic import ValidationError

from backend.app.omega_transfer_matrix import (
    TransferDomainBatchIn,
    TransferMatrixIn,
    evaluate_transfer_matrix,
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
