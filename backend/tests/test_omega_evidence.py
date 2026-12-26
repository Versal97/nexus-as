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

    def test_conflicting_stances_from_same_source_are_neutralized(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение с конфликтом источника.",
            evidence=[
                {"evidence_id": "a", "source_ref": "same-source", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "b", "source_ref": "SAME-SOURCE", "source_type": "primary",
                 "stance": "contradicts"},
                {"evidence_id": "c", "source_ref": "independent-source", "source_type": "secondary",
                 "stance": "supports"},
            ],
        ))
        self.assertEqual(result["status"], "evidence_supports_claim")
        self.assertEqual(result["conflicted_sources_excluded"], ["same-source"])
        self.assertEqual(result["support_strength"], 0.7)
        self.assertEqual(result["contradiction_strength"], 0.0)
        self.assertEqual(result["supporting_sources"], 1)
        self.assertEqual(result["contradicting_sources"], 0)

    def test_reused_evidence_id_with_different_content_is_excluded(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение с повторным ID.",
            evidence=[
                {"evidence_id": "same-id", "source_ref": "source-a", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "same-id", "source_ref": "source-b", "source_type": "primary",
                 "stance": "contradicts"},
            ],
        ))
        self.assertEqual(result["status"], "conflicted_evidence")
        self.assertEqual(result["evidence_count"], 0)
        self.assertEqual(result["conflicting_evidence_ids_excluded"], ["same-id"])
        self.assertEqual(result["support_strength"], 0.0)
        self.assertEqual(result["contradiction_strength"], 0.0)

    def test_conflict_only_evidence_is_not_misreported_as_insufficient_or_truth(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение с конфликтом источника.",
            evidence=[
                {"evidence_id": "a", "source_ref": "same-source", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "b", "source_ref": "same-source", "source_type": "primary",
                 "stance": "contradicts"},
            ],
        ))
        self.assertEqual(result["status"], "conflicted_evidence")
        self.assertEqual(result["evidence_index"], 0.0)
        self.assertEqual(result["conflicted_sources_excluded"], ["same-source"])

    def test_identical_duplicate_id_is_counted_once(self):
        item = {"evidence_id": "same", "source_ref": "source-a", "source_type": "primary",
                "stance": "supports"}
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение с точным дублем.",
            evidence=[item, item],
        ))
        self.assertEqual(result["evidence_count"], 1)
        self.assertEqual(result["duplicate_evidence_ids_ignored"], ["same"])
        self.assertEqual(result["conflicting_evidence_ids_excluded"], [])
\n

    def test_conflicted_source_is_excluded_but_independent_opposition_remains(self):
        result = evaluate_evidence_claim(EvidenceClaimIn(
            claim="Проверяемое утверждение с независимым опровержением.",
            evidence=[
                {"evidence_id": "a", "source_ref": "same-source", "source_type": "primary",
                 "stance": "supports"},
                {"evidence_id": "b", "source_ref": "same-source", "source_type": "primary",
                 "stance": "contradicts"},
                {"evidence_id": "c", "source_ref": "other-source", "source_type": "secondary",
                 "stance": "contradicts"},
            ],
        ))
        self.assertEqual(result["status"], "evidence_contradicts_claim")
        self.assertEqual(result["conflicted_sources_excluded"], ["same-source"])
        self.assertEqual(result["support_strength"], 0.0)
        self.assertEqual(result["contradiction_strength"], 0.7)

