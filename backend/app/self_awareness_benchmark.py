"""VERSAL Functional Self-Awareness Benchmark 1.0.

Measures explicit, externally inspectable self-model properties. It cannot
establish subjective experience or consciousness.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/self-awareness", tags=["self-awareness"])
VERSION = "1.0.0"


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
        if label in counts:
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
                and 0 <= confidence <= 1 and outcome in {"matched", "not_matched"}):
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
        "measures": ["identity_model", "capability_model", "limitation_model",
                     "evidence_classification", "forecast_feedback", "error_correction"],
        "proves_subjective_consciousness": False,
        "requires_explicit_evidence": True,
        "automatic_self_modification": False,
    }
