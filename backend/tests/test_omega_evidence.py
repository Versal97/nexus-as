from pydantic import ValidationError

from app.omega_evidence import EvidenceClaimIn, evaluate_evidence_claim


def test_empty_evidence_requires_abstention():
    result = evaluate_evidence_claim(EvidenceClaimIn(
        claim="Вода кипит при температуре около ста градусов."
    ))
    assert result["status"] == "insufficient_evidence"
    assert result["evidence_index"] == 0
    assert result["provider_calls"] == 0


def test_independent_primary_support_is_reported_as_evidence_not_truth():
    result = evaluate_evidence_claim(EvidenceClaimIn(
        claim="Проверяемое утверждение о конкретном событии.",
        evidence=[
            {"evidence_id": "a", "source_ref": "archive-a", "source_type": "primary",
             "stance": "supports", "independently_verified": True},
            {"evidence_id": "b", "source_ref": "archive-b", "source_type": "primary",
             "stance": "supports", "independently_verified": True},
        ],
    ))
    assert result["status"] == "evidence_supports_claim"
    assert result["supporting_sources"] == 2
    assert "вероятность" in result["interpretation"]


def test_conflicting_evidence_is_not_collapsed_to_a_winner():
    result = evaluate_evidence_claim(EvidenceClaimIn(
        claim="Два источника расходятся по утверждению.",
        evidence=[
            {"evidence_id": "a", "source_ref": "source-a", "source_type": "primary",
             "stance": "supports"},
            {"evidence_id": "b", "source_ref": "source-b", "source_type": "primary",
             "stance": "contradicts"},
        ],
    ))
    assert result["status"] == "mixed_evidence"
    assert result["evidence_index"] == 0
    assert result["supporting_sources"] == 1
    assert result["contradicting_sources"] == 1


def test_duplicate_source_does_not_inflate_strength_and_duplicate_id_is_ignored():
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
    assert result["evidence_count"] == 2
    assert result["support_strength"] == 1.0
    assert result["duplicate_evidence_ids_ignored"] == ["a"]


def test_blank_source_reference_is_rejected():
    try:
        EvidenceClaimIn(
            claim="Утверждение, для которого нет ссылки.",
            evidence=[{"evidence_id": "a", "source_ref": " ", "stance": "supports"}],
        )
    except ValidationError:
        return
    raise AssertionError("Blank evidence references must be rejected")
