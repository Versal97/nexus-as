"""Calibration metrics for VERSAL OMEGA confidence estimates.

Evaluates submitted probability/outcome pairs. It does not generate forecasts,
verify labels, or claim calibration from a small or biased sample.
"""
from __future__ import annotations

import hashlib
import json
import math
from pydantic import BaseModel, Field, field_validator


class CalibrationObservation(BaseModel):
    probability: float
    outcome: bool

    @field_validator("probability")
    @classmethod
    def probability_is_valid(cls, value: float) -> float:
        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError("Probability must be finite and between 0 and 1.")
        return value


class CalibrationBatchIn(BaseModel):
    system_id: str = Field(default="unspecified", min_length=1, max_length=80)
    batch_id: str | None = Field(default=None, min_length=1, max_length=100)
    observations: list[CalibrationObservation] = Field(min_length=10, max_length=10000)
    bin_count: int = Field(default=10, ge=2, le=20)

    @field_validator("system_id", "batch_id")
    @classmethod
    def identifiers_are_nonblank(cls, value):
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("System and batch identifiers cannot be blank.")
        return cleaned



def evaluate_calibration(body: CalibrationBatchIn) -> dict:
    rows = body.observations
    count = len(rows)
    canonical_rows = [
        {"probability": item.probability, "outcome": item.outcome}
        for item in rows
    ]
    evidence_fingerprint = hashlib.sha256(json.dumps(
        {"system_id": body.system_id, "batch_id": body.batch_id, "observations": canonical_rows},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()
    brier = sum((item.probability - float(item.outcome)) ** 2 for item in rows) / count
    eps = 1e-12
    log_loss = -sum(
        float(item.outcome) * math.log(max(item.probability, eps))
        + (1.0 - float(item.outcome)) * math.log(max(1.0 - item.probability, eps))
        for item in rows
    ) / count

    bins = []
    weighted_gap = 0.0
    for index in range(body.bin_count):
        lower = index / body.bin_count
        upper = (index + 1) / body.bin_count
        selected = [
            item for item in rows
            if lower <= item.probability < upper
            or (index == body.bin_count - 1 and item.probability == 1.0)
        ]
        if not selected:
            bins.append({
                "lower_bound": round(lower, 3),
                "upper_bound": round(upper, 3),
                "count": 0,
                "mean_confidence": None,
                "observed_frequency": None,
                "observed_frequency_wilson_95": None,
                "absolute_gap": None,
            })
            continue
        selected_count = len(selected)
        confidence = sum(item.probability for item in selected) / selected_count
        successes = sum(int(item.outcome) for item in selected)
        frequency = successes / selected_count
        gap = abs(confidence - frequency)
        weighted_gap += selected_count / count * gap

        # Wilson score interval communicates sampling uncertainty in the
        # observed outcome rate; it is not a confidence interval for model truth.
        z = 1.959963984540054
        z_squared = z * z
        denominator = 1.0 + z_squared / selected_count
        center = (frequency + z_squared / (2.0 * selected_count)) / denominator
        margin = (
            z * math.sqrt(
                frequency * (1.0 - frequency) / selected_count
                + z_squared / (4.0 * selected_count * selected_count)
            ) / denominator
        )
        bins.append({
            "lower_bound": round(lower, 3),
            "upper_bound": round(upper, 3),
            "count": selected_count,
            "mean_confidence": round(confidence, 6),
            "observed_frequency": round(frequency, 6),
            "observed_frequency_wilson_95": {
                "low": round(max(0.0, center - margin), 6),
                "high": round(min(1.0, center + margin), 6),
            },
            "absolute_gap": round(gap, 6),
        })

    prevalence = sum(int(item.outcome) for item in rows) / count
    base_rate_brier = sum((prevalence - int(item.outcome)) ** 2 for item in rows) / count
    return {
        "engine": "VERSAL OMEGA CALIBRATION LAB",
        "status": "evaluated",
        "system_id": body.system_id,
        "batch_id": body.batch_id,
        "sample_count": count,
        "evidence_fingerprint": evidence_fingerprint,
        "positive_outcome_rate": round(prevalence, 6),
        "brier_score": round(brier, 6),
        "base_rate_brier_score": round(base_rate_brier, 6),
        "brier_skill_score_vs_base_rate": (
            round(1.0 - brier / base_rate_brier, 6) if base_rate_brier > 0 else None
        ),
        "log_loss": round(log_loss, 6),
        "expected_calibration_error": round(weighted_gap, 6),
        "bins": bins,
        "interpretation": (
            "Меньше — лучше для Brier score, log loss и ECE. Brier skill score выше нуля "
            "лучше простого прогноза базовой частоты на этой выборке."
        ),
        "limitations": [
            "Результат зависит от качества и репрезентативности переданных меток.",
            "ECE чувствителен к числу интервалов и размеру выборки.",
            "Wilson-интервалы отражают выборочную неопределённость частоты исходов внутри интервала, а не истинность прогнозов.",
            "Широкий интервал при малом числе наблюдений означает, что частота исходов оценена неточно.",
            "Небольшая выборка не доказывает устойчивую калибровку.",
            "Нельзя сравнивать системы на разных выборках или разных правилах разметки.",
            "Метрики не измеряют общий интеллект и не подтверждают истинность отдельных ответов.",
        ],
        "provider_calls": 0,
        "external_network_calls": 0,
        "persistent_data_written": False,
    }
