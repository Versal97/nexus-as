import pytest
from pydantic import ValidationError

from app.omega_causal import CausalExperimentIn, evaluate_causal_design


def _case(**overrides):
    data = {
        "hypothesis": "Рандомизированное вмешательство улучшает результат теста.",
        "outcome_name": "test_accuracy",
        "sample_size": 120,
        "independent_replications": 3,
        "randomized_assignment": True,
        "control_group_present": True,
        "preregistered": True,
        "confounders_addressed": True,
        "blinded_evaluation": True,
        "effect_estimate": 0.12,
        "confidence_interval_low": 0.04,
        "confidence_interval_high": 0.20,
        "confidence_level": 0.95,
    }
    data.update(overrides)
    return CausalExperimentIn(**data)


def test_causal_design_gate_only_reports_consistency_not_causality():
    result = evaluate_causal_design(_case())
    assert result["status"] == "evidence_consistent_with_nonzero_effect"
    assert result["causal_claim_permitted"] is False
    assert result["provider_calls"] == 0


def test_missing_randomization_or_replication_blocks_design():
    result = evaluate_causal_design(_case(
        randomized_assignment=False,
        independent_replications=1,
    ))
    assert result["status"] == "design_not_ready"
    assert "randomized_assignment" in result["missing_requirements"]
    assert "at_least_two_independent_replications" in result["missing_requirements"]


def test_interval_crossing_zero_is_inconclusive():
    result = evaluate_causal_design(_case(
        confidence_interval_low=-0.03,
        confidence_interval_high=0.20,
    ))
    assert result["status"] == "inconclusive_interval_includes_zero"
    assert result["causal_claim_permitted"] is False


def test_inconsistent_interval_is_rejected():
    with pytest.raises(ValidationError):
        _case(effect_estimate=0.3)


def test_non_finite_statistics_are_rejected():
    with pytest.raises(ValidationError):
        _case(effect_estimate=float("nan"))
