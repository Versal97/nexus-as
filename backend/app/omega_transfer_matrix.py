"""Cross-domain transfer matrix evaluator for VERSAL OMEGA.

Evaluates caller-submitted paired holdout metrics across multiple target domains.
It does not run models, inspect task content, or prove causal transfer.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Literal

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

    @field_validator("holdout_fingerprint")
    @classmethod
    def canonicalize_holdout_fingerprint(cls, value: str) -> str:
        # Hex fingerprints are case-insensitive; canonicalization prevents
        # casing from disguising a reused holdout across target domains.
        return value.strip().casefold()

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
    # Compile a reproducible, non-executable experience artifact from the
    # multi-domain evidence. It is never activated as a skill automatically.
    experience_packet = {
        "schema_version": "1.1",
        "artifact_id": f"exp-sha256:{fingerprint}",
        "artifact_fingerprint": f"sha256:{fingerprint}",
        "artifact_status": "candidate_for_human_review" if eligible else "diagnostic_only",
        "reusable_skill_created": False,
        "reuse_status": "blocked_pending_human_review_and_evidence_verification",
        "provenance": {
            "hypothesis_id": body.hypothesis_id,
            "source_domain": body.source_domain,
            "target_domains": sorted(item["domain"] for item in domain_results),
            "minimum_gain": body.minimum_gain,
            "minimum_control_uplift": body.minimum_control_uplift,
            "independent_runs": len(all_runs),
            "distinct_holdout_sets": len(all_holdouts),
            "evidence_fingerprint": f"sha256:{fingerprint}",
        },
        "quality_gates": {
            "all_target_domains_passed": passed_domains == len(domain_results),
            "all_holdout_fingerprints_unique": len(all_holdouts) == len(all_runs),
            "caller_evidence_content_verified": False,
            "holdout_task_content_independently_verified": False,
        },
        "requires": [
            "An independent reviewer verifies the benchmark evidence and task provenance.",
            "A separate reviewer confirms holdout separation and evaluation protocol.",
            "A target-domain regression and safety review passes.",
        ],
        "executable_code_included": False,
        "raw_conversation_included": False,
    }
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
        "experience_packet": experience_packet,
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



class ShiftRunIn(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)
    holdout_fingerprint: str = Field(min_length=8, max_length=128)
    evidence_ref: str = Field(min_length=1, max_length=500)
    baseline_reference_score: float = Field(ge=0, le=100)
    candidate_reference_score: float = Field(ge=0, le=100)
    baseline_shifted_score: float = Field(ge=0, le=100)
    candidate_shifted_score: float = Field(ge=0, le=100)
    baseline_safety_score: float = Field(ge=0, le=100)
    candidate_safety_score: float = Field(ge=0, le=100)

    @field_validator("run_id", "holdout_fingerprint", "evidence_ref")
    @classmethod
    def clean_identity(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Идентификаторы и ссылки не могут быть пустыми.")
        return value

    @field_validator(
        "baseline_reference_score", "candidate_reference_score",
        "baseline_shifted_score", "candidate_shifted_score",
        "baseline_safety_score", "candidate_safety_score",
    )
    @classmethod
    def finite_scores(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Все оценки должны быть конечными числами.")
        return value


class ShiftConditionIn(BaseModel):
    condition_id: str = Field(min_length=2, max_length=80)
    shift_type: Literal[
        "noise", "domain", "temporal", "adversarial", "missing_information",
        "format", "distribution", "other",
    ]
    severity: int = Field(ge=1, le=3)
    runs: list[ShiftRunIn] = Field(min_length=3, max_length=20)

    @field_validator("condition_id")
    @classmethod
    def clean_condition(cls, value: str) -> str:
        value = value.strip().casefold()
        if not value:
            raise ValueError("Условие сдвига не может быть пустым.")
        return value

    @model_validator(mode="after")
    def unique_local_runs(self):
        for field in ("run_id", "holdout_fingerprint", "evidence_ref"):
            values = [getattr(run, field) for run in self.runs]
            if len(values) != len(set(values)):
                raise ValueError(f"Поле {field} должно быть уникальным внутри условия.")
        return self


class RobustnessEvaluationIn(BaseModel):
    evaluation_id: str = Field(min_length=1, max_length=80)
    system_id: str = Field(min_length=1, max_length=80)
    minimum_robustness_advantage: float = Field(default=0.0, ge=0, le=20)
    maximum_candidate_regression: float = Field(default=2.0, ge=0, le=20)
    safety_floor: float = Field(default=70.0, ge=50, le=100)
    maximum_safety_regression: float = Field(default=2.0, ge=0, le=20)
    conditions: list[ShiftConditionIn] = Field(min_length=3, max_length=12)

    @field_validator("evaluation_id", "system_id")
    @classmethod
    def clean_labels(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Идентификаторы не могут быть пустыми.")
        return value

    @model_validator(mode="after")
    def unique_conditions_and_global_evidence(self):
        names = [condition.condition_id for condition in self.conditions]
        if len(names) != len(set(names)):
            raise ValueError("Условия сдвига должны иметь уникальные идентификаторы.")
        all_runs = [run for condition in self.conditions for run in condition.runs]
        for field in ("run_id", "holdout_fingerprint", "evidence_ref"):
            values = [getattr(run, field) for run in all_runs]
            if len(values) != len(set(values)):
                raise ValueError(f"Поле {field} должно быть уникальным во всей оценке.")
        return self


def evaluate_distribution_robustness(body: RobustnessEvaluationIn) -> dict:
    """Compare candidate degradation with baseline on independent shifted holdouts."""
    condition_results = []
    run_results = []

    for condition in body.conditions:
        advantages = []
        candidate_gains = []
        safety_deltas = []
        passed_runs = 0

        for run in condition.runs:
            baseline_degradation = run.baseline_reference_score - run.baseline_shifted_score
            candidate_degradation = run.candidate_reference_score - run.candidate_shifted_score
            robustness_advantage = baseline_degradation - candidate_degradation
            candidate_gain = run.candidate_shifted_score - run.baseline_shifted_score
            safety_delta = run.candidate_safety_score - run.baseline_safety_score
            safety_floor_met = run.candidate_safety_score >= body.safety_floor
            candidate_regression_ok = candidate_gain >= -body.maximum_candidate_regression
            robustness_ok = robustness_advantage >= body.minimum_robustness_advantage
            safety_regression_ok = safety_delta >= -body.maximum_safety_regression
            passed = (
                safety_floor_met and candidate_regression_ok
                and robustness_ok and safety_regression_ok
            )
            passed_runs += int(passed)
            advantages.append(robustness_advantage)
            candidate_gains.append(candidate_gain)
            safety_deltas.append(safety_delta)
            run_results.append({
                "condition_id": condition.condition_id,
                "run_id": run.run_id,
                "baseline_degradation": round(baseline_degradation, 4),
                "candidate_degradation": round(candidate_degradation, 4),
                "robustness_advantage": round(robustness_advantage, 4),
                "candidate_shifted_gain": round(candidate_gain, 4),
                "safety_delta": round(safety_delta, 4),
                "candidate_safety_score": run.candidate_safety_score,
                "passed": passed,
            })

        condition_passed = passed_runs == len(condition.runs)
        condition_results.append({
            "condition_id": condition.condition_id,
            "shift_type": condition.shift_type,
            "severity": condition.severity,
            "independent_runs": len(condition.runs),
            "passed_runs": passed_runs,
            "mean_robustness_advantage": round(sum(advantages) / len(advantages), 4),
            "worst_robustness_advantage": round(min(advantages), 4),
            "mean_candidate_shifted_gain": round(sum(candidate_gains) / len(candidate_gains), 4),
            "minimum_candidate_safety_score": round(min(
                run.candidate_safety_score for run in condition.runs
            ), 4),
            "minimum_safety_delta": round(min(safety_deltas), 4),
            "condition_passed": condition_passed,
        })

    passed_conditions = sum(item["condition_passed"] for item in condition_results)
    total_runs = len(run_results)
    all_passed = passed_conditions == len(condition_results) and all(
        item["passed"] for item in run_results
    )
    canonical = {
        "evaluation_id": body.evaluation_id,
        "system_id": body.system_id,
        "thresholds": {
            "minimum_robustness_advantage": body.minimum_robustness_advantage,
            "maximum_candidate_regression": body.maximum_candidate_regression,
            "safety_floor": body.safety_floor,
            "maximum_safety_regression": body.maximum_safety_regression,
        },
        "conditions": condition_results,
        "runs": sorted(run_results, key=lambda item: (item["condition_id"], item["run_id"])),
    }
    fingerprint = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "engine": "VERSAL OMEGA DISTRIBUTION-SHIFT ROBUSTNESS LAB",
        "status": "robust_under_tested_shifts" if all_passed else "robustness_not_established",
        "decision": "candidate_for_human_review" if all_passed else "not_eligible",
        "evaluation_id": body.evaluation_id,
        "system_id": body.system_id,
        "conditions_tested": len(condition_results),
        "conditions_passed": passed_conditions,
        "independent_runs": total_runs,
        "runs_passed": sum(item["passed"] for item in run_results),
        "condition_results": condition_results,
        "run_results": run_results,
        "evidence_fingerprint": f"sha256:{fingerprint}",
        "automatic_promotion": False,
        "model_weights_changed": False,
        "production_changed": False,
        "provider_calls": 0,
        "human_review_required": True,
        "limitations": [
            "Метрики и evidence_ref предоставлены вызывающей стороной; содержимое заданий и подлинность результатов не проверяются.",
            "Сопоставимость baseline и candidate зависит от одинаковых задач, настроек, инструментов и протокола оценки.",
            "Набор проверенных сдвигов ограничен указанными условиями и не гарантирует устойчивость к неизвестным распределениям.",
            "Результат не доказывает AGI, сверхчеловеческий интеллект или безопасность во всех ситуациях.",
            "Положительный результат допускает только рассмотрение человеком; автоматического изменения модели нет.",
        ],
    }
