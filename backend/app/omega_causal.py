"""Causal-design gate for VERSAL OMEGA.

Checks whether a submitted experiment has basic design safeguards. It does not
verify the supplied metadata, recompute statistics, or establish causality.
"""
from __future__ import annotations

import math
from pydantic import BaseModel, Field, model_validator


class CausalExperimentIn(BaseModel):
    hypothesis: str = Field(min_length=8, max_length=1600)
    outcome_name: str = Field(min_length=2, max_length=120)
    sample_size: int = Field(ge=2, le=1_000_000)
    independent_replications: int = Field(ge=1, le=100)
    randomized_assignment: bool
    control_group_present: bool
    preregistered: bool
    confounders_addressed: bool
    blinded_evaluation: bool = False
    effect_estimate: float
    confidence_interval_low: float
    confidence_interval_high: float
    confidence_level: float = Field(default=0.95, gt=0.5, lt=1.0)

    @model_validator(mode="after")
    def validate_numbers(self):
        numbers = (
            self.effect_estimate, self.confidence_interval_low,
            self.confidence_interval_high, self.confidence_level,
        )
        if not all(math.isfinite(value) for value in numbers):
            raise ValueError("All statistical values must be finite.")
        if self.confidence_interval_low > self.confidence_interval_high:
            raise ValueError("Confidence interval lower bound exceeds upper bound.")
        if not self.confidence_interval_low <= self.effect_estimate <= self.confidence_interval_high:
            raise ValueError("Effect estimate must lie within the reported confidence interval.")
        return self


def evaluate_causal_design(body: CausalExperimentIn) -> dict:
    requirements = {
        "randomized_assignment": body.randomized_assignment,
        "control_group_present": body.control_group_present,
        "preregistered": body.preregistered,
        "confounders_addressed": body.confounders_addressed,
        "blinded_evaluation": body.blinded_evaluation,
        "at_least_two_independent_replications": body.independent_replications >= 2,
        "minimum_sample_size_20": body.sample_size >= 20,
    }
    missing = [key for key, passed in requirements.items() if not passed]
    interval_excludes_zero = (
        body.confidence_interval_low > 0 or body.confidence_interval_high < 0
    )
    if missing:
        status = "design_not_ready"
    elif not interval_excludes_zero:
        status = "inconclusive_interval_includes_zero"
    else:
        status = "evidence_consistent_with_nonzero_effect"

    return {
        "engine": "VERSAL OMEGA CAUSAL DESIGN GATE",
        "status": status,
        "hypothesis": body.hypothesis,
        "outcome_name": body.outcome_name,
        "design_checks": requirements,
        "missing_requirements": missing,
        "effect_estimate": body.effect_estimate,
        "confidence_interval": {
            "low": body.confidence_interval_low,
            "high": body.confidence_interval_high,
            "confidence_level": body.confidence_level,
        },
        "interval_excludes_zero": interval_excludes_zero,
        "independent_replications": body.independent_replications,
        "sample_size": body.sample_size,
        "blinded_evaluation_reported": body.blinded_evaluation,
        "causal_claim_permitted": False,
        "interpretation": (
            "Результат согласуется с ненулевым эффектом при указанных условиях, "
            "но причинность не подтверждена автоматически."
            if status == "evidence_consistent_with_nonzero_effect" else
            "Доверительный интервал включает ноль; эффект остаётся неопределённым."
            if status == "inconclusive_interval_includes_zero" else
            "Дизайн не проходит минимальные проверки; причинный вывод делать нельзя."
        ),
        "limitations": [
            "Поля дизайна и статистики предоставлены вызывающей стороной и не проверяются по исходным данным.",
            "Модуль не пересчитывает доверительный интервал, мощность теста или размер эффекта.",
            "Смещения измерения, выборки и публикации могут сохраняться даже при выполнении перечисленных условий.",
            "Ослеплённая оценка снижает риск смещения измерения; отсутствие ослепления блокирует прохождение минимального OMEGA gate, если ослепление применимо.",
            "Для причинного вывода необходимы аудит протокола, исходные данные и независимое воспроизведение.",
        ],
        "provider_calls": 0,
        "external_network_calls": 0,
        "persistent_data_written": False,
    }
