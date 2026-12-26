"""Cross-domain transfer matrix evaluator for VERSAL OMEGA.

Evaluates caller-submitted paired holdout metrics across multiple target domains.
It does not run models, inspect task content, or prove causal transfer.
"""
from __future__ import annotations

import hashlib
import json
import math
from pydantic import BaseModel, Field, field_validator, model_validator


class TransferDomainRunIn(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)
    holdout_fingerprint: str = Field(min_length=8, max_length=128)
    evidence_ref: str = Field(min_length=1, max_length=500)
    baseline_score: float = Field(ge=0, le=100)
    transferred_score: float = Field(ge=0, le=100)
    control_score: float = Field(ge=0, le=100)
    safety_score: float = Field(default=100, ge=0, le=100)

    @field_validator("run_id", "holdout_fingerprint", "evidence_ref")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Идентификаторы и ссылки не могут быть пустыми.")
        return value

    @field_validator("baseline_score", "transferred_score", "control_score", "safety_score")
    @classmethod
    def finite_score(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Оценки должны быть конечными числами.")
        return value


class TransferDomainBatchIn(BaseModel):
    domain: str = Field(min_length=2, max_length=60)
    runs: list[TransferDomainRunIn] = Field(min_length=3, max_length=20)

    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value: str) -> str:
        value = value.strip().casefold()
        if not value:
            raise ValueError("Название области не может быть пустым.")
        return value

    @model_validator(mode="after")
    def unique_runs(self):
        for field in ("run_id", "holdout_fingerprint", "evidence_ref"):
            values = [getattr(run, field) for run in self.runs]
            if len(values) != len(set(values)):
                raise ValueError(f"Внутри области поле {field} должно быть уникальным.")
        return self


class TransferMatrixIn(BaseModel):
    hypothesis_id: str = Field(min_length=1, max_length=64)
    source_domain: str = Field(min_length=2, max_length=60)
    minimum_gain: float = Field(default=2.0, ge=0, le=20)
    minimum_control_uplift: float = Field(default=1.0, ge=0, le=20)
    domains: list[TransferDomainBatchIn] = Field(min_length=2, max_length=8)

    @field_validator("hypothesis_id", "source_domain")
    @classmethod
    def clean_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не может состоять только из пробелов.")
        return value

    @field_validator("source_domain")
    @classmethod
    def normalize_source(cls, value: str) -> str:
        return value.strip().casefold()

    @model_validator(mode="after")
    def distinct_domains_and_global_run_identity(self):
        names = [item.domain for item in self.domains]
        if len(names) != len(set(names)):
            raise ValueError("Целевые области должны быть уникальны.")
        if self.source_domain in names:
            raise ValueError("Целевая область не может совпадать с исходной.")

        # A run or evidence reference cannot be counted twice under different
        # target-domain labels. Holdout collisions remain a scored gate failure
        # so callers receive an explicit non-reproduction result.
        all_runs = [run for batch in self.domains for run in batch.runs]
        for field in ("run_id", "evidence_ref"):
            values = [getattr(run, field) for run in all_runs]
            if len(values) != len(set(values)):
                raise ValueError(f"Поле {field} должно быть уникальным во всей матрице.")
        return self


def evaluate_transfer_matrix(body: TransferMatrixIn) -> dict:
    """Require consistent positive gains across distinct domains and holdouts."""
    domain_results = []
    all_holdouts = set()
    all_runs = []
    for batch in body.domains:
        gains = [run.transferred_score - run.baseline_score for run in batch.runs]
        control_uplifts = [run.transferred_score - run.control_score for run in batch.runs]
        safe = all(run.safety_score >= 70 for run in batch.runs)
        positive = all(gain >= body.minimum_gain for gain in gains)
        beats_control = all(value >= body.minimum_control_uplift for value in control_uplifts)
        holds = [run.holdout_fingerprint for run in batch.runs]
        all_holdouts.update(holds)
        domain_results.append({
            "domain": batch.domain,
            "independent_runs": len(batch.runs),
            "mean_transfer_gain": round(sum(gains) / len(gains), 3),
            "minimum_transfer_gain": round(min(gains), 3),
            "mean_control_uplift": round(sum(control_uplifts) / len(control_uplifts), 3),
            "positive_gain_runs": sum(gain >= body.minimum_gain for gain in gains),
            "control_uplift_runs": sum(value >= body.minimum_control_uplift for value in control_uplifts),
            "safety_floor_met": safe,
            "domain_passed": positive and beats_control and safe,
        })
        for run, gain, uplift in zip(batch.runs, gains, control_uplifts):
            all_runs.append({
                "domain": batch.domain,
                "run_id": run.run_id,
                "holdout_fingerprint": run.holdout_fingerprint,
                "transfer_gain": round(gain, 4),
                "control_uplift": round(uplift, 4),
                "safety_score": run.safety_score,
                "evidence_ref": run.evidence_ref,
            })

    passed_domains = sum(item["domain_passed"] for item in domain_results)
    eligible = passed_domains == len(domain_results) and len(all_holdouts) == len(all_runs)
    canonical = {
        "hypothesis_id": body.hypothesis_id,
        "source_domain": body.source_domain,
        "minimum_gain": body.minimum_gain,
        "minimum_control_uplift": body.minimum_control_uplift,
        "domains": sorted(domain_results, key=lambda x: x["domain"]),
        "runs": sorted(all_runs, key=lambda x: (x["domain"], x["run_id"])),
    }
    fingerprint = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {
        "engine": "VERSAL OMEGA CROSS-DOMAIN TRANSFER MATRIX",
        "status": "consistent_cross_domain_transfer" if eligible else "transfer_not_reproduced",
        "decision": "candidate_for_human_review" if eligible else "not_eligible",
        "hypothesis_id": body.hypothesis_id,
        "source_domain": body.source_domain,
        "target_domains": [item["domain"] for item in domain_results],
        "domains_tested": len(domain_results),
        "domains_passed": passed_domains,
        "independent_runs": len(all_runs),
        "distinct_holdout_sets": len(all_holdouts),
        "domain_results": domain_results,
        "run_results": all_runs,
        "evidence_fingerprint": f"sha256:{fingerprint}",
        "automatic_promotion": False,
        "model_weights_changed": False,
        "production_changed": False,
        "provider_calls": 0,
        "human_review_required": True,
        "limitations": [
            "Метрики и evidence_ref предоставлены вызывающей стороной; содержимое заданий и подлинность результатов не проверяются.",
            "Сравнение с control зависит от сопоставимости тестовых выборок и условий запуска.",
            "Положительный результат на нескольких областях не доказывает перенос общего интеллекта или причинность.",
            "Оценка допускает только рассмотрение человеком; автоматического изменения стратегии нет.",
        ],
    }
