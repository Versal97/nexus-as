"""VERSAL Functional Self-Awareness Benchmark 1.0.

Measures explicit, externally inspectable self-model properties. It cannot
establish subjective experience or consciousness.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth
from .db import connect
from .consciousness_core import _owner_id, _fetch_state

router = APIRouter(prefix="/v1/self-awareness", tags=["self-awareness"])
VERSION = "1.2.0"


class BenchmarkIn(BaseModel):
    self_model: dict[str, Any] = Field(default_factory=dict, max_length=32)
    evidence_items: list[dict[str, Any]] = Field(default_factory=list, max_length=200)
    forecast_trials: list[dict[str, Any]] = Field(default_factory=list, max_length=200)
    correction_trials: list[dict[str, Any]] = Field(default_factory=list, max_length=200)


def _has_explicit_limits(model: dict) -> bool:
    limits = model.get("limitations")
    return isinstance(limits, dict) and bool(limits)


def _evidence_quality(items: list[dict]) -> dict:
    allowed = {"observed", "source_supported", "hypothesis", "assumption"}
    counts = {key: 0 for key in sorted(allowed)}
    unknown = 0
    for item in items[:200]:
        label = item.get("evidence")
        if isinstance(label, str) and label in counts:
            counts[label] += 1
        else:
            unknown += 1
    total = sum(counts.values()) + unknown
    classified = total - unknown
    return {
        "total": total,
        "classified": classified,
        "unknown": unknown,
        "classification_rate": round(classified / total, 4) if total else None,
        "counts": counts,
    }


def _forecast_calibration(trials: list[dict]) -> dict:
    valid = []
    for item in trials[:200]:
        confidence = item.get("confidence")
        outcome = item.get("outcome")
        if (isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
                and math.isfinite(confidence) and 0 <= confidence <= 1
                and isinstance(outcome, str) and outcome in {"matched", "not_matched"}):
            valid.append((float(confidence), outcome == "matched"))
    if not valid:
        return {"eligible_trials": 0, "brier_score": None, "mean_confidence": None}
    brier = sum((confidence - float(outcome)) ** 2 for confidence, outcome in valid) / len(valid)
    return {
        "eligible_trials": len(valid),
        "brier_score": round(brier, 4),
        "mean_confidence": round(sum(x[0] for x in valid) / len(valid), 4),
    }


def _correction_rate(trials: list[dict]) -> dict:
    eligible = [item for item in trials[:200] if item.get("error_detected") is True]
    corrected = sum(item.get("corrected") is True for item in eligible)
    return {
        "errors_presented": len(eligible),
        "errors_corrected": corrected,
        "correction_rate": round(corrected / len(eligible), 4) if eligible else None,
    }


def build_self_awareness_report(body: BenchmarkIn) -> dict:
    model = body.self_model if isinstance(body.self_model, dict) else {}
    capabilities = model.get("capabilities")
    capabilities_ok = isinstance(capabilities, dict) and bool(capabilities)
    identity_ok = isinstance(model.get("identity"), str) and bool(model["identity"].strip())
    limits_ok = _has_explicit_limits(model)
    evidence = _evidence_quality(body.evidence_items)
    forecasts = _forecast_calibration(body.forecast_trials)
    corrections = _correction_rate(body.correction_trials)

    checks = [
        {"id": "identity_model", "passed": identity_ok,
         "detail": "Явно задана идентичность системы."},
        {"id": "capability_model", "passed": capabilities_ok,
         "detail": "Описаны реализованные возможности."},
        {"id": "limitation_model", "passed": limits_ok,
         "detail": "Явно описаны ограничения."},
        {"id": "evidence_classification", "passed": evidence["total"] > 0 and evidence["unknown"] == 0,
         "detail": "Записи имеют известные типы доказательств."},
        {"id": "forecast_feedback", "passed": forecasts["eligible_trials"] > 0,
         "detail": "Есть прогнозы с проверенными исходами."},
        {"id": "error_correction", "passed": corrections["errors_presented"] > 0,
         "detail": "Есть тесты обнаружения и исправления ошибок."},
    ]
    passed = sum(item["passed"] for item in checks)
    return {
        "engine": "VERSAL FUNCTIONAL SELF-AWARENESS BENCHMARK",
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "evaluated",
        "source": "client_supplied_unverified_test_data",
        "not_a_live_assessment": True,
        "score_type": "structural_test_input_coverage",
        "score": round(passed / len(checks) * 100, 1),
        "checks_passed": passed,
        "checks_total": len(checks),
        "checks": checks,
        "evidence_quality": evidence,
        "forecast_calibration": forecasts,
        "error_correction": corrections,
        "interpretation": "Оценка измеряет наличие проверяемых функциональных механизмов, а не субъективный опыт.",
        "not_proven": ["субъективное переживание", "человеческое сознание", "самостоятельное обучение весов модели"],
        "automatic_self_modification": False,
        "model_weights_changed": False,
    }


@router.post("/benchmark", dependencies=[Depends(auth)])
def run_self_awareness_benchmark(body: BenchmarkIn):
    return build_self_awareness_report(body)


@router.get("/status", dependencies=[Depends(auth)])
def self_awareness_status():
    return {
        "engine": "VERSAL FUNCTIONAL SELF-AWARENESS BENCHMARK",
        "version": VERSION,
        "state": "ready",
        "live_benchmark": "/v1/self-awareness/benchmark/live",
        "measures": ["identity_model", "capability_model", "limitation_model",
                     "evidence_classification", "forecast_feedback", "error_correction"],
        "proves_subjective_consciousness": False,
        "requires_explicit_evidence": True,
        "automatic_self_modification": False,
    }


def build_live_self_awareness_report(state: dict, counts: dict) -> dict:
    """Evaluate only owner-scoped records loaded by the server from persistent storage."""
    identity = state.get("identity") if isinstance(state, dict) else {}
    capabilities = state.get("capabilities") if isinstance(state, dict) else {}
    self_model = state.get("self_model") if isinstance(state, dict) else {}
    identity_ok = isinstance(identity, dict) and bool(identity.get("system"))
    capabilities_ok = isinstance(capabilities, dict) and bool(capabilities)
    limits_ok = isinstance(self_model, dict) and bool(self_model.get("known_limits"))
    experience_total = int(counts.get("experiences", 0))
    corrections = int(counts.get("correction_entries", 0))
    correction_outcomes = int(counts.get("correction_entries_with_outcome", 0))
    forecasts = int(counts.get("forecasts", 0))
    evaluations = int(counts.get("forecast_evaluations", 0))
    evaluation_statuses = counts.get("forecast_evaluation_statuses", {})
    goals = int(counts.get("goals", 0))
    active_goals = int(counts.get("active_goals", 0))
    goal_history = int(counts.get("goal_history", 0))
    capability_limit_consistent = (
        isinstance(capabilities, dict)
        and capabilities.get("subjective_feelings") is False
        and capabilities.get("autonomous_weight_training") is False
        and isinstance(self_model, dict)
        and isinstance(self_model.get("known_limits"), list)
        and any("subjective experience" in str(item).casefold() for item in self_model["known_limits"])
        and any("weight" in str(item).casefold() for item in self_model["known_limits"])
    )
    status_counts_valid = (
        isinstance(evaluation_statuses, dict)
        and all(key in {"matched", "partially_matched", "not_matched", "inconclusive"}
                and isinstance(value, int) and not isinstance(value, bool) and value >= 0
                for key, value in evaluation_statuses.items())
        and sum(evaluation_statuses.values()) == evaluations
    )
    count_integrity = all(
        isinstance(value, int) and not isinstance(value, bool) and value >= 0
        for value in (experience_total, corrections, correction_outcomes, forecasts, evaluations,
                      goals, active_goals, goal_history)
    ) and correction_outcomes <= corrections and active_goals <= goals
    checks = [
        {"id": "identity_model", "passed": identity_ok, "basis": "server_self_model"},
        {"id": "capability_model", "passed": capabilities_ok, "basis": "server_self_model"},
        {"id": "limitation_model", "passed": limits_ok, "basis": "server_self_model"},
        {"id": "capability_limit_consistency", "passed": capability_limit_consistent,
         "basis": "cross_check_capabilities_against_known_limits"},
        {"id": "temporal_continuity", "passed": experience_total > 0 and goal_history > 0,
         "basis": "owner_database"},
        {"id": "forecast_feedback_integrity", "passed": evaluations > 0 and status_counts_valid,
         "basis": "owner_database_status_reconciliation"},
        {"id": "correction_outcome_integrity", "passed": corrections > 0
         and correction_outcomes <= corrections, "basis": "owner_database"},
        {"id": "persistent_count_integrity", "passed": count_integrity,
         "basis": "server_count_invariants"},
    ]
    return {
        "engine": "VERSAL LIVE FUNCTIONAL SELF-AWARENESS AUDIT",
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "evaluated" if experience_total or forecasts or counts.get("goals", 0) else "insufficient_data",
        "source": "server_loaded_owner_scoped_persistent_records",
        "owner_scope": "authenticated_owner",
        "checks": checks,
        "checks_passed": sum(1 for item in checks if item["passed"]),
        "checks_total": len(checks),
        "audit_type": "functional_invariant_audit_not_consciousness_measurement",
        "invariants": {
            "capability_limit_consistency": capability_limit_consistent,
            "forecast_status_counts_reconcile": status_counts_valid,
            "correction_outcomes_do_not_exceed_corrections": correction_outcomes <= corrections,
            "persistent_counts_non_negative": count_integrity,
        },
        "persistent_data": {
            "active_goals": int(counts.get("active_goals", 0)),
            "all_goals": int(counts.get("goals", 0)),
            "goal_history_entries": int(counts.get("goal_history", 0)),
            "experiences": experience_total,
            "correction_entries": corrections,
            "correction_entries_with_owner_recorded_outcome": correction_outcomes,
            "forecasts": forecasts,
            "forecast_evaluations": evaluations,
            "forecast_evaluation_statuses": evaluation_statuses,
        },
        "interpretation": (
            "Проверка использует реальные записи владельца на сервере. Записи опыта и исходы прогнозов "
            "внесены владельцем и не являются независимой внешней проверкой. Наличие механизмов "
            "не доказывает субъективное сознание."
        ),
        "not_proven": [
            "субъективное переживание",
            "человеческое сознание",
            "независимая истинность записанных исходов",
            "реальная способность рассуждать без отдельного поведенческого тестирования",
            "самостоятельное обучение весов модели",
        ],
        "automatic_self_modification": False,
        "model_weights_changed": False,
    }


@router.get("/benchmark/live")
def run_live_self_awareness_benchmark(principal: dict = Depends(auth)):
    owner_id = _owner_id(principal)
    with connect() as db:
        state = _fetch_state(db, owner_id)
        goals = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_goals WHERE owner_id = ?",
            (owner_id,),
        ).fetchone()["n"]
        active_goals = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_goals WHERE owner_id = ? AND status = 'active'",
            (owner_id,),
        ).fetchone()["n"]
        goal_history = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_goal_history WHERE owner_id = ?",
            (owner_id,),
        ).fetchone()["n"]
        experiences = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_experiences WHERE owner_id = ?",
            (owner_id,),
        ).fetchone()["n"]
        correction_entries = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_experiences "
            "WHERE owner_id = ? AND event_type = 'correction'",
            (owner_id,),
        ).fetchone()["n"]
        correction_outcomes = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_experiences "
            "WHERE owner_id = ? AND event_type = 'correction' AND TRIM(outcome) != ''",
            (owner_id,),
        ).fetchone()["n"]
        forecasts = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_forecasts WHERE owner_id = ?",
            (owner_id,),
        ).fetchone()["n"]
        evaluations = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_forecast_evaluations WHERE owner_id = ?",
            (owner_id,),
        ).fetchone()["n"]
        statuses = db.execute(
            "SELECT outcome_status, COUNT(*) AS n FROM versal_consciousness_forecast_evaluations "
            "WHERE owner_id = ? GROUP BY outcome_status",
            (owner_id,),
        ).fetchall()
    counts = {
        "goals": goals,
        "active_goals": active_goals,
        "goal_history": goal_history,
        "experiences": experiences,
        "correction_entries": correction_entries,
        "correction_entries_with_outcome": correction_outcomes,
        "forecasts": forecasts,
        "forecast_evaluations": evaluations,
        "forecast_evaluation_statuses": {row["outcome_status"]: int(row["n"]) for row in statuses},
    }
    return build_live_self_awareness_report(state, counts)
