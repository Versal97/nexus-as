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
VERSION = "1.4.0"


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
    """Score each identified forecast once; the latest supplied assessment wins."""
    latest_by_id = {}
    unidentified = []
    repeated = 0
    for item in trials[:200]:
        forecast_id = item.get("forecast_id")
        if isinstance(forecast_id, str) and forecast_id.strip():
            key = forecast_id.strip()
            if key in latest_by_id:
                repeated += 1
            latest_by_id[key] = item
        else:
            unidentified.append(item)

    valid = []
    for item in [*latest_by_id.values(), *unidentified]:
        confidence = item.get("confidence")
        outcome = item.get("outcome")
        if (isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
                and math.isfinite(confidence) and 0 <= confidence <= 1
                and isinstance(outcome, str) and outcome in {"matched", "not_matched"}):
            valid.append((float(confidence), outcome == "matched"))
    if not valid:
        return {
            "eligible_trials": 0, "unique_forecast_count": 0,
            "identified_forecasts": len(latest_by_id),
            "repeated_forecast_trials": repeated,
            "unidentified_trials": len(unidentified),
            "brier_score": None, "mean_confidence": None,
        }
    brier = sum((confidence - float(outcome)) ** 2 for confidence, outcome in valid) / len(valid)
    return {
        "eligible_trials": len(valid),
        "unique_forecast_count": len(valid),
        "identified_forecasts": len(latest_by_id),
        "repeated_forecast_trials": repeated,
        "unidentified_trials": len(unidentified),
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
    """Audit owner-scoped records and validate raw count invariants without coercion."""
    state = state if isinstance(state, dict) else {}
    counts = counts if isinstance(counts, dict) else {}
    identity = state.get("identity", {})
    capabilities = state.get("capabilities", {})
    self_model = state.get("self_model", {})
    identity = identity if isinstance(identity, dict) else {}
    capabilities = capabilities if isinstance(capabilities, dict) else {}
    self_model = self_model if isinstance(self_model, dict) else {}

    count_keys = (
        "experiences", "correction_entries", "correction_entries_with_outcome",
        "forecasts", "forecast_evaluations", "goals", "active_goals", "goal_history",
        "orphan_forecast_evaluations", "orphan_goal_history_entries",
        "invalid_experience_event_types", "invalid_goal_states",
    )
    raw_counts = {key: counts.get(key, 0) for key in count_keys}
    count_types_valid = all(type(value) is int and value >= 0 for value in raw_counts.values())
    safe_counts = {
        key: value if type(value) is int and value >= 0 else 0
        for key, value in raw_counts.items()
    }
    experience_total = safe_counts["experiences"]
    corrections = safe_counts["correction_entries"]
    correction_outcomes = safe_counts["correction_entries_with_outcome"]
    forecasts = safe_counts["forecasts"]
    evaluations = safe_counts["forecast_evaluations"]
    goals = safe_counts["goals"]
    active_goals = safe_counts["active_goals"]
    goal_history = safe_counts["goal_history"]

    evaluation_statuses = counts.get("forecast_evaluation_statuses", {})
    allowed_statuses = {"matched", "partially_matched", "not_matched", "inconclusive"}
    status_counts_valid = (
        isinstance(evaluation_statuses, dict)
        and all(isinstance(key, str) and key in allowed_statuses
                and type(value) is int and value >= 0
                for key, value in evaluation_statuses.items())
        and sum(evaluation_statuses.values()) == evaluations
    )
    has_persistent_records = any(value > 0 for value in safe_counts.values())
    relationships_integrity = (
        has_persistent_records
        and safe_counts["orphan_forecast_evaluations"] == 0
        and safe_counts["orphan_goal_history_entries"] == 0
    )
    schema_integrity = (
        has_persistent_records
        and safe_counts["invalid_experience_event_types"] == 0
        and safe_counts["invalid_goal_states"] == 0
    )
    count_integrity = (
        has_persistent_records
        and count_types_valid
        and correction_outcomes <= corrections
        and active_goals <= goals
        and relationships_integrity
        and schema_integrity
    )
    known_limits = self_model.get("known_limits", [])
    known_limits = known_limits if isinstance(known_limits, list) else []
    limits_text = [str(item).casefold() for item in known_limits]
    capability_limit_consistent = (
        capabilities.get("subjective_feelings") is False
        and capabilities.get("autonomous_weight_training") is False
        and any("subjective experience" in item for item in limits_text)
        and any("weight" in item for item in limits_text)
    )

    checks = [
        {"id": "identity_model", "passed": bool(identity.get("system")), "basis": "server_self_model"},
        {"id": "capability_model", "passed": bool(capabilities), "basis": "server_self_model"},
        {"id": "limitation_model", "passed": bool(known_limits), "basis": "server_self_model"},
        {"id": "capability_limit_consistency", "passed": capability_limit_consistent,
         "basis": "cross_check_capabilities_against_known_limits"},
        {"id": "persistent_history_presence", "passed": experience_total > 0 and goal_history > 0,
         "basis": "owner_database_record_presence"},
        {"id": "forecast_feedback_integrity", "passed": evaluations > 0 and status_counts_valid,
         "basis": "owner_database_status_reconciliation"},
        {"id": "correction_outcome_integrity", "passed": corrections > 0
         and correction_outcomes <= corrections and count_types_valid,
         "basis": "owner_database"},
        {"id": "persistent_count_integrity", "passed": count_integrity,
         "basis": "raw_server_count_invariants"},
        {"id": "owner_relationship_integrity", "passed": relationships_integrity,
         "basis": "owner_scoped_foreign_record_reconciliation"},
        {"id": "record_schema_integrity", "passed": schema_integrity,
         "basis": "allowed_event_and_goal_state_values"},
    ]
    return {
        "engine": "VERSAL LIVE FUNCTIONAL SELF-AWARENESS AUDIT",
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "evaluated" if experience_total or forecasts or goals else "insufficient_data",
        "source": "server_loaded_owner_scoped_persistent_records",
        "owner_scope": "authenticated_owner",
        "checks": checks,
        "checks_passed": sum(1 for item in checks if item["passed"]),
        "checks_total": len(checks),
        "audit_type": "functional_invariant_audit_not_consciousness_measurement",
        "invariants": {
            "capability_limit_consistency": capability_limit_consistent,
            "forecast_status_counts_reconcile": status_counts_valid,
            "correction_outcomes_do_not_exceed_corrections": count_types_valid and correction_outcomes <= corrections,
            "owner_relationships_consistent": relationships_integrity,
            "record_schema_consistent": schema_integrity,
            "persistent_counts_consistent": count_integrity,
        },
        "persistent_data": {
            "active_goals": active_goals,
            "all_goals": goals,
            "goal_history_entries": goal_history,
            "experiences": experience_total,
            "correction_entries": corrections,
            "correction_entries_with_owner_recorded_outcome": correction_outcomes,
            "forecasts": forecasts,
            "forecast_evaluations": evaluations,
            "forecast_evaluation_statuses": evaluation_statuses if isinstance(evaluation_statuses, dict) else {},
            "orphan_forecast_evaluations": safe_counts["orphan_forecast_evaluations"],
            "orphan_goal_history_entries": safe_counts["orphan_goal_history_entries"],
            "invalid_experience_event_types": safe_counts["invalid_experience_event_types"],
            "invalid_goal_states": safe_counts["invalid_goal_states"],
        },
        "interpretation": (
            "Проверка использует реальные записи владельца на сервере. Записи опыта и исходы прогнозов "
            "внесены владельцем и не являются независимой внешней проверкой. Проверка истории подтверждает "
            "наличие записей, но не доказывает непрерывность субъективного опыта. Наличие механизмов "
            "не доказывает субъективное сознание."
        ),
        "not_proven": [
            "субъективное переживание",
            "человеческое сознание",
            "независимая истинность записанных исходов",
            "непрерывность субъективного опыта",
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
        orphan_forecast_evaluations = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_forecast_evaluations AS evaluation "
            "LEFT JOIN versal_consciousness_forecasts AS forecast "
            "ON forecast.id = evaluation.forecast_id AND forecast.owner_id = evaluation.owner_id "
            "WHERE evaluation.owner_id = ? AND forecast.id IS NULL",
            (owner_id,),
        ).fetchone()["n"]
        orphan_goal_history_entries = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_goal_history AS history "
            "LEFT JOIN versal_consciousness_goals AS goal "
            "ON goal.id = history.goal_id AND goal.owner_id = history.owner_id "
            "WHERE history.owner_id = ? AND goal.id IS NULL",
            (owner_id,),
        ).fetchone()["n"]
        invalid_experience_event_types = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_experiences "
            "WHERE owner_id = ? AND event_type NOT IN "
            "('observation', 'decision', 'outcome', 'correction', 'reflection')",
            (owner_id,),
        ).fetchone()["n"]
        invalid_goal_states = db.execute(
            "SELECT COUNT(*) AS n FROM versal_consciousness_goals "
            "WHERE owner_id = ? AND (status NOT IN "
            "('active', 'paused', 'completed', 'cancelled') "
            "OR progress < 0 OR progress > 100)",
            (owner_id,),
        ).fetchone()["n"]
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
        "orphan_forecast_evaluations": orphan_forecast_evaluations,
        "orphan_goal_history_entries": orphan_goal_history_entries,
        "invalid_experience_event_types": invalid_experience_event_types,
        "invalid_goal_states": invalid_goal_states,
    }
    return build_live_self_awareness_report(state, counts)
