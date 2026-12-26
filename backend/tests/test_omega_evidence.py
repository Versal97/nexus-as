import unittest
from pydantic import ValidationError

from backend.app.omega_evidence import EvidenceClaimIn, evaluate_evidence_claim


class OmegaEvidenceTests(unittest.TestCase):
    def test_empty_evidence_requires_abstention(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Вода кипит при температуре около ста градусов."
        ))
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["evidence_index"], 0)
        self.assertEqual(result["provider_calls"], 0)

    def test_independent_primary_support_is_not_claimed_as_truth(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение о конкретном событии.",
            evidence=[
                {"evidence_id": "a", "source_ref": "archive-a", "source_type": "primary",
                 "stance": "supports", "independently_verified": True},
                {"evidence_id": "b", "source_ref": "archive-b", "source_type": "primary",
                 "stance": "supports", "independently_verified": True},
            ],
        ))
        self.assertEqual(result["status"], "evidence_supports_claim")
        self.assertEqual(result["supporting_sources"], 2)
        self.assertIn("вероятность", result["interpretation"])

    def test_conflicting_evidence_is_not_collapsed_to_a_winner(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Два источника расходятся по утверждению.",
            evidence=[
                {"evidence_id": "a", "source_ref": "source-a", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "b", "source_ref": "source-b", "source_type": "primary",
                 "stance": "contradicts"},
            ],
        ))
        self.assertEqual(result["status"], "mixed_evidence")
        self.assertEqual(result["evidence_index"], 0)
        self.assertEqual(result["supporting_sources"], 1)
        self.assertEqual(result["contradicting_sources"], 1)

    def test_duplicate_source_does_not_inflate_strength(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение с повторной ссылкой.",
            evidence=[
                {"evidence_id": "a", "source_ref": "same-source", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "b", "source_ref": "SAME-SOURCE", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "a", "source_ref": "other-source", "source_type": "primary",
                 "stance": "supports"},
            ],
        ))
        self.assertEqual(result["evidence_count"], 2)
        self.assertEqual(result["support_strength"], 1.0)
        self.assertEqual(result["duplicate_evidence_ids_ignored"], ["a"])

    def test_blank_source_reference_is_rejected(self):
        with self.assertRaises(ValidationError):
            EvidenceClaimIn(
                claim="Утверждение, для которого нет ссылки.",
                evidence=[{"evidence_id": "a", "source_ref": " ", "stance": "supports"}],
            )
