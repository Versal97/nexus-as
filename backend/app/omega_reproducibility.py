"""Independent-run reproducibility gate for VERSAL OMEGA research cycles.

The evaluator checks caller-submitted run metadata and paired metrics. It does
not execute models, verify external evidence, or claim statistical significance.
"""
from __future__ import annotations

import hashlib
import json
import math
from pydantic import BaseModel, Field, field_validator, model_validator


class ReproducibilityRunIn(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)
    run_fingerprint: str = Field(min_length=8, max_length=128)
    dataset_fingerprint: str = Field(min_length=8, max_length=128)
    holdout_fingerprint: str = Field(min_length=8, max_length=128)
    evaluator_version: str = Field(min_length=1, max_length=40)
    evidence_ref: str = Field(min_length=1, max_length=500)
    baseline_score: float = Field(ge=0, le=100)
    candidate_score: float = Field(ge=0, le=100)
    baseline_pass_rate: float = Field(ge=0, le=1)
    candidate_pass_rate: float = Field(ge=0, le=1)

    @field_validator("run_id", "run_fingerprint", "dataset_fingerprint",
                     "holdout_fingerprint", "evaluator_version", "evidence_ref")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Идентификаторы и ссылки не могут быть пустыми.")
        return value

    @field_validator("baseline_score", "candidate_score", "baseline_pass_rate", "candidate_pass_rate")
    @classmethod
    def finite_metric(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Метрики должны быть конечными числами.")
        return value


class ReproducibilityBatchIn(BaseModel):
    hypothesis_id: str = Field(min_length=1, max_length=64)
    dimension: str = Field(min_length=1, max_length=64)
    minimum_gain: float = Field(default=2.0, ge=0, le=20)
    runs: list[ReproducibilityRunIn] = Field(min_length=1, max_length=20)

    @field_validator("hypothesis_id", "dimension")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не может состоять только из пробелов.")
        return value

    @model_validator(mode="after")
    def unique_run_identity(self):
        for field in ("run_id", "run_fingerprint", "holdout_fingerprint", "evidence_ref"):
            values = [getattr(run, field) for run in self.runs]
            if len(values) != len(set(values)):
                raise ValueError(f"Каждый независимый запуск должен иметь уникальное поле {field}.")
        datasets = {run.dataset_fingerprint for run in self.runs}
        evaluators = {run.evaluator_version for run in self.runs}
        if len(datasets) != 1:
            raise ValueError("Все прогоны должны использовать один fingerprint набора заданий.")
        if len(evaluators) != 1:
            raise ValueError("Все прогоны должны использовать одну версию evaluator.")
        return self


def evaluate_reproducibility(body: ReproducibilityBatchIn) -> dict:
    """Require repeated paired gains, stable pass rates, and distinct holdouts."""
    rows = []
    for run in body.runs:
        gain = round(run.candidate_score - run.baseline_score, 4)
        pass_rate_delta = round(run.candidate_pass_rate - run.baseline_pass_rate, 4)
        rows.append({
            "run_id": run.run_id,
            "gain": gain,
            "pass_rate_delta": pass_rate_delta,
            "gain_threshold_met": gain >= body.minimum_gain,
            "pass_rate_not_regressed": pass_rate_delta >= 0,
            "evidence_ref": run.evidence_ref,
            "holdout_fingerprint": run.holdout_fingerprint,
        })

    required_runs = 3
    enough_runs = len(rows) >= required_runs
    positive_runs = sum(row["gain_threshold_met"] for row in rows)
    safe_runs = sum(row["pass_rate_not_regressed"] for row in rows)
    eligible = (
        enough_runs
        and positive_runs == len(rows)
        and safe_runs == len(rows)
    )
    canonical = {
        "hypothesis_id": body.hypothesis_id,
        "dimension": body.dimension,
        "minimum_gain": body.minimum_gain,
        "runs": sorted(rows, key=lambda item: item["run_id"]),
    }
    fingerprint = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if not enough_runs:
        status = "insufficient_independent_runs"
    elif eligible:
        status = "reproduced_across_independent_runs"
    else:
        status = "not_reproduced"

    return {
        "engine": "VERSAL OMEGA REPRODUCIBILITY GATE",
        "status": status,
        "decision": "candidate_for_human_review" if eligible else "not_eligible",
        "hypothesis_id": body.hypothesis_id,
        "dimension": body.dimension,
        "runs_received": len(rows),
        "minimum_independent_runs": required_runs,
        "positive_gain_runs": positive_runs,
        "pass_rate_nonregression_runs": safe_runs,
        "distinct_holdout_sets": len({row["holdout_fingerprint"] for row in rows}),
        "runs": rows,
        "evidence_fingerprint": f"sha256:{fingerprint}",
        "statistical_significance_claimed": False,
        "automatic_approval": False,
        "model_weights_changed": False,
        "production_changed": False,
        "provider_calls": 0,
        "human_review_required": True,
        "limitations": [
            "Метрики, fingerprint и ссылки переданы вызывающей стороной; их подлинность автоматически не проверяется.",
            "Разные fingerprint holdout-наборов не доказывают независимость их формирования.",
            "Пороговая повторяемость не заменяет доверительные интервалы, мощность теста и статистический анализ.",
            "Результат допускает только человеческое рассмотрение, а не автоматическое принятие гипотезы.",
        ],
    }
