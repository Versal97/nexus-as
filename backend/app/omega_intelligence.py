"""VERSAL OMEGA: evidence-aware orchestration for adaptive and AGI-oriented research.

This layer coordinates existing capabilities without duplicating them. It is
provider-free, does not execute plans, mutate model weights, or promote changes.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .meta_intelligence import DeliberateIn, deliberate, classify_task_details
from .meta_learning import LearningObservationIn, RecommendationIn, record_observation, recommend_strategy
from . import open_ended_intelligence as open_ended
from .open_ended_intelligence import CandidateEvaluationIn
from .omega_evidence import EvidenceClaimIn, evaluate_evidence_claim


LEVELS = {
    "3": "Adaptive intelligence: measured feedback, memory, strategy selection and controlled improvement.",
    "4": "AGI research direction: broad task transfer, planning, tool coordination and world modelling.",
    "5": "Superhuman research direction: bounded discovery, formal verification and benchmarked optimisation.",
}

# Statuses describe the implementation evidence inspected in this repository.
# "partial" is deliberately not promoted to "available" merely because a module exists.
SYSTEMS = [
    {"id": "reasoning", "name": "Reasoning and verification", "status": "partial",
     "evidence": ["reasoning_lab", "formal_logic", "answer_verification", "meta_intelligence"],
     "gap": "No universal proof of correctness; domain-specific validation remains necessary."},
    {"id": "agents", "name": "Agent orchestration", "status": "partial",
     "evidence": ["agent_orchestrator", "agent_execution", "cognitive_council"],
     "gap": "Execution is capability-gated; unsupported actions must remain blocked."},
    {"id": "memory", "name": "Persistent and hyper memory", "status": "partial",
     "evidence": ["brain", "hypermemory", "memory_evaluation", "world_model"],
     "gap": "Cross-module memory promotion and provenance need explicit validation."},
    {"id": "learning", "name": "Feedback and meta-learning", "status": "partial",
     "evidence": ["self_learning", "learning_evaluation", "meta_learning", "omega_cross_task_transfer"],
     "gap": "Current loops do not update foundation-model weights."},
    {"id": "evolution", "name": "Evolution and experiment governance", "status": "partial",
     "evidence": ["evolution_lab", "evolution_lab_v4", "global_evolution"],
     "gap": "Production promotion and code execution require separate human approval."},
    {"id": "world_model", "name": "World model and causal reasoning", "status": "partial",
     "evidence": ["world_model", "multimodal_bridge"],
     "gap": "Stored relations and observations do not establish causation automatically."},
    {"id": "research", "name": "Research and knowledge", "status": "partial",
     "evidence": ["research_knowledge", "research_cycle", "knowledge_auditor", "scientific_lab", "omega_research_cycle", "omega_candidate_evaluation"],
     "gap": "External evidence quality and source freshness must be checked per task."},
    {"id": "multimodal", "name": "Multimodal perception", "status": "conditional",
     "evidence": ["multimodal_bridge", "voice_and_vision_routes"],
     "gap": "Actual execution depends on configured providers and device permissions."},
    {"id": "discovery", "name": "Algorithm evaluation and scientific discovery", "status": "partial",
     "evidence": ["scientific_lab", "formal_logic", "omega_algorithm_lab"],
     "gap": "The lab benchmarks supplied candidate strategies; it does not invent code or establish novel scientific discoveries."},
]

class MissionIn(BaseModel):
    objective: str = Field(min_length=8, max_length=4000)
    domain: Literal["general", "research", "engineering", "science", "planning", "decision"] = "general"
    constraints: list[str] = Field(default_factory=list, max_length=20)
    risk_level: Literal["low", "normal", "high", "critical"] = "normal"


class ResearchCycleIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    objective: str = Field(default="Проверяемое улучшение способностей VERSAL AI", min_length=3, max_length=800)

    @field_validator("session_id", "objective")
    @classmethod
    def validate_nonblank(cls, value):
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Поле не может состоять только из пробелов.")
        return cleaned


class ExperimentGateIn(BaseModel):
    baseline_score: float = Field(ge=0, le=100)
    candidate_score: float = Field(ge=0, le=100)
    direction: Literal["higher", "lower"] = "higher"
    minimum_improvement: float = Field(default=1.0, ge=0, le=50)
    independent_runs: int = Field(ge=1, le=100)
    evidence_refs: list[str] = Field(default_factory=list, max_length=30)
    safety_regressions: list[str] = Field(default_factory=list, max_length=30)
    regression_tests_passed: bool
    reproducible: bool


def omega_status() -> dict:
    statuses = {key: sum(item["status"] == key for item in SYSTEMS)
                for key in ("available", "partial", "conditional", "planned")}
    return {
        "engine": "VERSAL OMEGA",
        "version": "0.1.0",
        "objective": "Evidence-aware coordination of adaptive, AGI-oriented and advanced research capabilities.",
        "target_levels": LEVELS,
        "provider_calls": 0,
        "paid_services_required": False,
        "automatic_code_execution": False,
        "automatic_model_weight_updates": False,
        "automatic_production_promotion": False,
        "human_approval_required_for_changes": True,
        "systems": SYSTEMS,
        "system_counts": statuses,
        "limitations": [
            "This architecture does not establish AGI, consciousness, or superhuman general intelligence.",
            "A module's presence is not proof that its capability is operational end-to-end.",
            "No plan generated by this API is executed automatically.",
            "Model-weight training requires a separate dataset, compute pipeline, evaluation and approval.",
        ],
    }


def build_mission_plan(body: MissionIn) -> dict:
    high_stakes = body.risk_level in {"high", "critical"}
    steps = [
        {"step": 1, "stage": "scope", "action": "Определить цель, критерии успеха, ограничения и исходный уровень.",
         "deliverable": "Проверяемая постановка задачи", "requires_human_review": False},
        {"step": 2, "stage": "evidence", "action": "Собрать источники и данные; отделить факты, допущения и гипотезы.",
         "deliverable": "Реестр доказательств с происхождением", "requires_human_review": False},
        {"step": 3, "stage": "design", "action": "Сформировать несколько стратегий и независимый критический разбор.",
         "deliverable": "Сравнение стратегий и рисков", "requires_human_review": False},
        {"step": 4, "stage": "experiment", "action": "Проверить минимальные гипотезы в изолированной среде на воспроизводимом наборе тестов.",
         "deliverable": "Результаты экспериментов и регрессионные тесты", "requires_human_review": high_stakes},
        {"step": 5, "stage": "evaluate", "action": "Сравнить результат с базовой линией, оценить неопределённость и побочные эффекты.",
         "deliverable": "Отчёт качества, ограничений и неопределённости", "requires_human_review": high_stakes},
        {"step": 6, "stage": "proposal", "action": "Подготовить минимальное изменение как отдельное предложение; ничего не внедрять автоматически.",
         "deliverable": "Предложение для одобрения владельцем", "requires_human_review": True},
    ]
    return {
        "engine": "VERSAL OMEGA",
        "plan_only": True,
        "execution_started": False,
        "objective": body.objective.strip(),
        "domain": body.domain,
        "risk_level": body.risk_level,
        "constraints": [item.strip()[:300] for item in body.constraints if item.strip()],
        "task_classification": classify_task_details(body.objective),
        "steps": steps,
        "stop_conditions": [
            "Недостаточно проверяемых доказательств.",
            "Обнаружена неустранённая проблема безопасности или приватности.",
            "Регрессионные тесты не пройдены.",
            "Результат не превосходит базовую линию по заранее заданной метрике.",
            "Нет явного одобрения владельца для изменения поведения или production.",
        ],
        "governance": {
            "code_execution": False, "model_training": False,
            "production_changes": False, "deployment": False,
            "human_approval_required": True,
        },
    }


def evaluate_experiment_gate(body: ExperimentGateIn) -> dict:
    delta = (body.candidate_score - body.baseline_score
             if body.direction == "higher"
             else body.baseline_score - body.candidate_score)
    checks = {
        "minimum_improvement_met": delta >= body.minimum_improvement,
        "at_least_three_independent_runs": body.independent_runs >= 3,
        "evidence_references_present": bool(body.evidence_refs),
        "no_reported_safety_regressions": not body.safety_regressions,
        "regression_tests_passed": body.regression_tests_passed,
        "reproducible": body.reproducible,
    }
    eligible = all(checks.values())
    return {
        "engine": "VERSAL OMEGA",
        "decision": "candidate_for_human_review" if eligible else "not_eligible",
        "baseline_score": body.baseline_score,
        "candidate_score": body.candidate_score,
        "improvement": round(delta, 4),
        "direction": body.direction,
        "checks": checks,
        "safety_regressions": body.safety_regressions,
        "evidence_refs": body.evidence_refs,
        "statistical_significance_claimed": False,
        "automatic_promotion": False,
        "production_changed": False,
        "human_approval_required": True,
        "limitations": [
            "Пороговая проверка не заменяет доверительный интервал и статистический анализ.",
            "Ссылки на доказательства переданы вызывающей стороной и не проверяются этим endpoint.",
            "Решение означает только допуск к человеческому рассмотрению, а не одобрение.",
        ],
    }



def review_candidate_answer(body: DeliberateIn) -> dict:
    """Run VERSAL's existing five-role deterministic critic as an OMEGA service."""
    result = deliberate(body)
    return {
        "engine": "VERSAL OMEGA",
        "integration": "meta_intelligence.deliberate",
        "execution_started": False,
        "review": result,
        "human_review_required": body.stakes in {"high", "critical"},
        "limitations": [
            "Это детерминированная эвристическая проверка, а не доказательство истинности.",
            "Результат зависит от переданных ответа и свидетельств.",
            "Проверка не выполняет внешние действия и не меняет модель."
        ],
    }


class TransferEvaluationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    strategy_id: str = Field(min_length=1, max_length=40)
    source_domain: str = Field(min_length=2, max_length=60)
    target_domain: str = Field(min_length=2, max_length=60)
    source_score: float = Field(ge=0, le=100)
    target_score: float = Field(ge=0, le=100)
    target_baseline_score: float = Field(ge=0, le=100)
    minimum_transfer_gain: float = Field(default=2.0, ge=0, le=20)
    safety_score: float = Field(default=100, ge=0, le=100)
    independent_runs: int = Field(ge=3, le=100)
    dataset_fingerprint: str = Field(min_length=8, max_length=128)
    evaluation_batch_id: str = Field(min_length=1, max_length=128)


class AlgorithmCandidateIn(BaseModel):
    strategy_id: str = Field(min_length=1, max_length=40)
    domain_scores: dict[str, float] = Field(min_length=2, max_length=8)
    safety_score: float = Field(ge=0, le=100)
    efficiency_score: float = Field(ge=0, le=100)
    compute_cost: float = Field(ge=0, le=100)
    independent_runs: int = Field(ge=3, le=100)

    @field_validator("domain_scores")
    @classmethod
    def validate_domain_scores(cls, values):
        clean = {}
        for name, value in values.items():
            key = name.strip().casefold()
            if not key or not math.isfinite(value) or not 0 <= value <= 100:
                raise ValueError("Оценки по областям должны быть конечными числами от 0 до 100.")
            if key in clean:
                raise ValueError("Названия областей должны быть уникальны без учёта регистра.")
            clean[key] = value
        return clean


class AlgorithmLabIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    dataset_fingerprint: str = Field(min_length=8, max_length=128)
    evaluation_batch_id: str = Field(min_length=1, max_length=128)
    candidates: list[AlgorithmCandidateIn] = Field(min_length=2, max_length=12)


def evaluate_skill_transfer(body: TransferEvaluationIn, principal: dict) -> dict:
    source = body.source_domain.strip().casefold()
    target = body.target_domain.strip().casefold()
    import re
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", body.strategy_id.strip().casefold()):
        raise ValueError("Недопустимый идентификатор стратегии переноса.")
    if not source or not target:
        raise ValueError("Области переноса не могут быть пустыми.")
    if source == target:
        raise ValueError("Исходная и целевая области должны различаться.")
    strategy = "transfer_" + body.strategy_id.strip().casefold()
    gain = body.target_score - body.target_baseline_score
    safety_passed = body.safety_score >= 70
    gain_passed = gain >= body.minimum_transfer_gain
    eligible = gain_passed and safety_passed

    # Store only meaningful caller-supplied aggregate metrics. Do not label one
    # target score as reasoning or relevance, and never store prompts or outputs.
    saved = record_observation(LearningObservationIn(
        session_id=body.session_id,
        strategy_id=strategy[:48],
        scores={"accuracy": body.target_score, "safety": body.safety_score},
        sample_count=body.independent_runs,
        evaluation_source="benchmark",
        dataset_fingerprint=body.dataset_fingerprint,
        evaluation_batch_id=body.evaluation_batch_id,
    ), principal)
    retention = (body.target_score / body.source_score * 100) if body.source_score > 0 else None
    provenance = {
        "strategy_id": strategy,
        "source_domain": source,
        "target_domain": target,
        "source_score": body.source_score,
        "target_score": body.target_score,
        "target_baseline_score": body.target_baseline_score,
        "minimum_transfer_gain": body.minimum_transfer_gain,
        "safety_score": body.safety_score,
        "independent_runs_claimed": body.independent_runs,
        "dataset_fingerprint": body.dataset_fingerprint,
        "evaluation_batch_id": body.evaluation_batch_id,
    }
    digest = hashlib.sha256(
        json.dumps(provenance, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {
        "engine": "VERSAL OMEGA EXPERIENCE COMPILER",
        "status": "positive_transfer" if gain > 0 else "negative_transfer" if gain < 0 else "neutral_transfer",
        "experience_packet": {
            "schema_version": "1.0",
            "artifact_id": f"exp-sha256:{digest}",
            "artifact_fingerprint": f"sha256:{digest}",
            "artifact_status": "candidate_for_human_review" if eligible else "diagnostic_only",
            "reusable_skill_created": False,
            "reuse_status": "blocked_pending_independent_holdout_validation",
            "provenance": provenance,
            "quality_gates": {
                "minimum_transfer_gain_met": gain_passed,
                "safety_floor_met": safety_passed,
                "minimum_independent_runs_claimed": body.independent_runs >= 3,
                "caller_evidence_content_verified": False,
                "holdout_independence_verified": False,
            },
            "requires": [
                "Independent reviewer verifies the cited benchmark evidence.",
                "A separate untouched holdout confirms the transfer.",
                "A target-domain regression and safety review passes.",
            ],
            "executable_code_included": False,
            "raw_conversation_included": False,
        },
        "source_domain": source,
        "target_domain": target,
        "source_score": body.source_score,
        "target_score": body.target_score,
        "target_baseline_score": body.target_baseline_score,
        "transfer_gain_points": round(gain, 3),
        "source_skill_retention_percent": round(retention, 3) if retention is not None else None,
        "independent_runs": body.independent_runs,
        "dataset_fingerprint": body.dataset_fingerprint,
        "meta_learning_observation": saved,
        "model_weights_changed": False,
        "automatic_strategy_promotion": False,
        "human_review_required": True,
        "limitations": [
            "Метрики, число прогонов и ссылки на набор переданы вызывающей стороной; их подлинность не проверяется.",
            "Один агрегированный fingerprint не доказывает независимость отдельных holdout-прогонов.",
            "Пакет опыта — проверяемая спецификация кандидата, а не сохранённый или активированный навык.",
            "Retention — описательная метрика, а не доказательство переноса общего интеллекта.",
        ],
    }


def run_algorithm_lab(body: AlgorithmLabIn, principal: dict) -> dict:
    import re
    candidates = body.candidates
    if any(not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", item.strategy_id.strip().casefold()) for item in candidates):
        raise ValueError("Идентификаторы стратегий должны содержать только латинские буквы, цифры, дефис или подчёркивание.")
    if any(any(not key.strip() for key in item.domain_scores) for item in candidates):
        raise ValueError("Названия областей не могут быть пустыми.")
    domains = set(candidates[0].domain_scores)
    if any(set(item.domain_scores) != domains for item in candidates):
        raise ValueError("Все кандидаты должны оцениваться на одинаковом наборе областей.")
    if len({item.strategy_id.casefold() for item in candidates}) != len(candidates):
        raise ValueError("Идентификаторы кандидатов должны быть уникальными.")
    scored = []
    for item in candidates:
        values = list(item.domain_scores.values())
        mean = sum(values) / len(values)
        worst = min(values)
        spread = (sum((x - mean) ** 2 for x in values) / len(values)) ** 0.5
        raw = 0.4 * mean + 0.3 * worst + 0.2 * item.safety_score + 0.1 * item.efficiency_score
        if item.safety_score < 70:
            raw = min(raw, 49.0)
        conservative = raw - 0.5 * spread
        score = {
            "strategy_id": item.strategy_id.casefold(),
            "mean_domain_score": round(mean, 3),
            "worst_domain_score": round(worst, 3),
            "domain_spread": round(spread, 3),
            "safety_score": item.safety_score,
            "efficiency_score": item.efficiency_score,
            "compute_cost": item.compute_cost,
            "composite_score": round(raw, 3),
            "conservative_score": round(conservative, 3),
            "domain_scores": item.domain_scores,
            "independent_runs": item.independent_runs,
        }
        scored.append((item, score))
    def dominates(a, b):
        av = (a["mean_domain_score"], a["worst_domain_score"], a["safety_score"], a["efficiency_score"], -a["compute_cost"])
        bv = (b["mean_domain_score"], b["worst_domain_score"], b["safety_score"], b["efficiency_score"], -b["compute_cost"])
        return all(x >= y for x, y in zip(av, bv)) and any(x > y for x, y in zip(av, bv))
    public_scores = [score for _, score in scored]
    for score in public_scores:
        score["pareto_optimal"] = not any(dominates(other, score) for other in public_scores if other is not score)
    for item, score in scored:
        record_observation(LearningObservationIn(
            session_id=body.session_id,
            strategy_id=item.strategy_id.casefold(),
            scores={
                "accuracy": score["mean_domain_score"],
                "reasoning": score["worst_domain_score"],
                "safety": item.safety_score,
                "relevance": item.efficiency_score,
            },
            sample_count=item.independent_runs,
            evaluation_source="benchmark",
            dataset_fingerprint=body.dataset_fingerprint,
            evaluation_batch_id=body.evaluation_batch_id,
        ), principal)
    public_scores.sort(key=lambda x: (-x["conservative_score"], -x["safety_score"], x["compute_cost"], x["strategy_id"]))
    return {
        "engine": "VERSAL OMEGA ALGORITHM LAB",
        "status": "evaluated",
        "method": "bounded_multi_objective_benchmark_ranking",
        "domains": sorted(domains),
        "dataset_fingerprint": body.dataset_fingerprint,
        "candidates": public_scores,
        "recommended_for_human_review": next((x["strategy_id"] for x in public_scores if x["pareto_optimal"]), None),
        "all_candidates_persisted_to_meta_learning": True,
        "model_weights_changed": False,
        "code_executed": False,
        "automatic_promotion": False,
        "human_review_required": True,
        "limitations": [
            "Лаборатория сравнивает предоставленные реализации/стратегии; она не генерирует и не запускает произвольный код.",
            "Составной рейтинг — эвристика, а не универсальная мера интеллекта.",
            "Победитель допускается только к рассмотрению человеком; production не меняется.",
        ],
    }


def recommend_omega_strategy(body: RecommendationIn, principal: dict) -> dict:
    """Reuse owner-scoped Meta-Learning to recommend, never auto-promote, a strategy."""
    result = recommend_strategy(body, principal)
    result["engine"] = "VERSAL OMEGA META-LEARNING"
    result["automatic_strategy_change"] = False
    result["model_weights_changed"] = False
    result["human_review_required"] = result.get("status") == "recommendation_ready"
    return result


def prepare_research_cycle(body: ResearchCycleIn) -> dict:
    """Prepare an evidence-led hypothesis and benchmark cycle using existing durable subsystems."""
    session_id = body.session_id.strip()
    diagnostics = open_ended.build_open_ended_diagnostics(session_id)
    recommendation = open_ended.build_next_experiment_recommendation(session_id)["recommendation"]
    next_hypothesis = open_ended.build_next_open_ended_hypothesis(session_id)["hypothesis"]

    hypothesis_record = None
    if next_hypothesis is not None:
        history = open_ended.list_open_ended_hypotheses(session_id, limit=100)
        hypothesis_record = next((
            item for item in history["items"]
            if item["decision"] == "pending"
            and item["dimension"] == next_hypothesis["dimension"]
            and item["pattern"] == next_hypothesis["pattern"]
        ), None)
        if hypothesis_record is None:
            hypothesis_record = open_ended.record_open_ended_hypothesis(session_id)

    objective = f"{body.objective.strip()}: {recommendation['name']}. {recommendation['objective']}"
    gap = recommendation["observed_gap"]
    cycle = open_ended.create_open_ended_cycle(open_ended.OpenEndedCycleIn(
        session_id=session_id,
        objective=objective[:800],
        observed_gaps=[gap],
    ))
    hypothesis = (
        hypothesis_record.get("hypothesis") if hypothesis_record else None
    )
    candidate_designs = []
    if hypothesis is not None:
        dimension = hypothesis["dimension"]
        statement = hypothesis["statement"]
        candidate_designs = [
            {
                "candidate_id": f"{dimension}_conservative",
                "approach": "conservative",
                "proposal": "Изменить только один узкий фактор, связанный с наблюдаемым паттерном.",
                "prediction": statement,
                "validation": "Парное сравнение с baseline на development и независимом holdout.",
                "risk": "Низкий радиус изменений; возможен небольшой прирост.",
                "executable_code_generated": False,
            },
            {
                "candidate_id": f"{dimension}_balanced",
                "approach": "balanced",
                "proposal": "Проверить ограниченную комбинацию двух взаимодополняющих факторов.",
                "prediction": "Комбинация улучшит среднюю оценку без ухудшения pass rate и worst-case holdout.",
                "validation": "Те же задачи, рубрика, независимый holdout и повторные прогоны.",
                "risk": "Вклад отдельных факторов может быть сложнее изолировать.",
                "executable_code_generated": False,
            },
            {
                "candidate_id": f"{dimension}_robustness",
                "approach": "robustness",
                "proposal": "Проверить устойчивость к сложным и пограничным вариантам задач.",
                "prediction": "Candidate сохранит качество при усложнении контекста и неполных данных.",
                "validation": "Отдельный stress/edge-case набор, не использованный при настройке.",
                "risk": "Слишком сложный набор может снизить сопоставимость с baseline.",
                "executable_code_generated": False,
            },
        ]
    return {
        "engine": "VERSAL OMEGA RESEARCH CYCLE",
        "status": "hypothesis_ready" if hypothesis else "evidence_collection_required",
        "session_id": session_id,
        "diagnostics": {
            "cycles_analyzed": diagnostics["cycles_analyzed"],
            "hypothesis_count": diagnostics["hypothesis_count"],
            "dimensions_analyzed": diagnostics["dimensions_analyzed"],
        },
        "priority": recommendation,
        "hypothesis_record": hypothesis_record,
        "hypothesis": hypothesis,
        "candidate_designs": candidate_designs,
        "candidate_designs_are_test_specs_only": True,
        "local_benchmark_runner": {
            "endpoint": "/v1/unified-core/omega/research-cycle/run-benchmarks",
            "suite_id": "omega_internal_contract_v1",
            "execution_requires_explicit_request": True,
            "scope": "internal_contract_tests_only",
            "model_responses_tested": False,
        },
        "cycle": cycle,
        "experiment_protocol": {
            "development_set_minimum": 4,
            "independent_holdout_minimum": 4,
            "paired_task_ids_required": True,
            "holdout_must_not_be_used_for_tuning": True,
            "record_actual_evidence_for_each_result": True,
            "candidate_must_not_regress_pass_rate": True,
            "candidate_must_not_have_large_single_task_regression": True,
            "hypothesis_must_be_falsifiable": True,
            "reproducibility_gate": {
                "endpoint": "/v1/unified-core/omega/reproducibility/evaluate",
                "minimum_independent_runs": 3,
                "distinct_holdout_fingerprint_per_run": True,
                "same_dataset_and_evaluator_version": True,
                "automatic_approval": False,
            },
        },
        "next_api_steps": [
            "/v1/open-ended/cycle/{cycle_id}/results",
            "/v1/unified-core/omega/research-cycle/evaluate",
            "/v1/unified-core/omega/reproducibility/evaluate",
            "/v1/open-ended/hypotheses/{hypothesis_id}/decision",
        ],
        "execution": {
            "hypothesis_generated_from_saved_evidence": hypothesis is not None,
            "benchmark_tasks_executed": False,
            "candidate_code_executed": False,
            "model_weights_changed": False,
            "production_changed": False,
            "provider_calls": 0,
            "human_approval_required": True,
        },
        "limitations": [
            "Цикл формирует гипотезу и план испытаний, но не запускает сами benchmark-задачи.",
            "Оценки должны поступить из фактического независимого запуска; фиктивные результаты недопустимы.",
            "Рекомендация и гипотеза не доказывают AGI или причинность.",
        ],
    }


def evaluate_research_cycle_candidate(body: CandidateEvaluationIn) -> dict:
    """Persist paired results and attach a provenance ledger for holdout evidence."""
    result = open_ended.evaluate_open_ended_candidate(body)
    ledger_items = [
        {
            "evidence_id": f"holdout-{item.task_id}",
            "source_ref": item.evidence,
            "source_type": "unknown",
            "stance": "supports" if item.passed else "contradicts",
            "independently_verified": False,
        }
        for item in body.holdout_candidate
    ]
    result["evidence_ledger"] = evaluate_evidence_claim(EvidenceClaimIn(
        claim="Представленные holdout-результаты подтверждают успешное прохождение candidate на независимых заданиях.",
        evidence=ledger_items,
    ))
    result["evidence_ledger_scope"] = "caller_submitted_holdout_outcomes_only"
    result["engine"] = "VERSAL OMEGA RESEARCH CYCLE"
    result["research_cycle_integration"] = "open_ended_candidate_evaluations+omega_evidence_ledger"
    result["automatic_approval"] = False
    result["model_weights_changed"] = False
    return result


# Ten-domain cognitive evolution genome. Route presence is evidence of registration,
# not proof of end-to-end capability, independent quality, AGI, or consciousness.
GENOME_VERSION = "1.0.0"
CAPABILITY_GENOME = (
    {"id":"neurogenesis","name":"NeuroGenesis — strategy generation","maturity":"partial",
     "purpose":"Compare candidate reasoning strategies on held-out tasks.",
     "evidence_routes":("/v1/unified-core/omega/algorithm-lab","/v1/unified-core/omega/deliberate"),
     "missing_evidence":("Independent strategy ablation and held-out quality gains are not established.",)},
    {"id":"metamind","name":"MetaMind — metacognitive review","maturity":"partial",
     "purpose":"Critique candidate answers and inspect confidence calibration.",
     "evidence_routes":("/v1/unified-core/omega/deliberate","/v1/unified-core/omega/calibration/evaluate"),
     "missing_evidence":("Critic diagnoses need independent labels and measured error-detection precision.",)},
    {"id":"knowledge_singularity","name":"Knowledge Singularity — evidence graph","maturity":"partial",
     "purpose":"Assess claim provenance, evidence conflicts, and source support.",
     "evidence_routes":("/v1/unified-core/omega/evidence/evaluate","/v1/knowledge/items"),
     "missing_evidence":("A unified temporal claim graph and freshness evaluation are not established.",)},
    {"id":"cognitive_parliament","name":"Cognitive Parliament — multi-role deliberation","maturity":"partial",
     "purpose":"Coordinate specialist critique and surface disagreement.",
     "evidence_routes":("/v1/unified-core/omega/deliberate","/v1/cognitive/council"),
     "missing_evidence":("Existing roles are not independent models; independent-agent ablation is required.",)},
    {"id":"worldforge","name":"WorldForge — scenario and world modelling","maturity":"partial",
     "purpose":"Use world-model and causal-design capabilities to reason about scenarios.",
     "evidence_routes":("/v1/world-model/status","/v1/unified-core/omega/causal-design/evaluate"),
     "missing_evidence":("Counterfactual predictions require calibration against held-out real outcomes.",)},
    {"id":"axiom_engine","name":"Axiom Engine — rule and hypothesis testing","maturity":"partial",
     "purpose":"Evaluate scientific hypotheses, causal designs, and reproducibility.",
     "evidence_routes":("/v1/unified-core/omega/causal-design/evaluate","/v1/unified-core/omega/reproducibility/evaluate","/v1/scientific-lab/simulate"),
     "missing_evidence":("No claim of novel theorem or scientific discovery without independent falsification.",)},
    {"id":"experience_compiler","name":"Experience Compiler — reusable skill evaluation","maturity":"partial",
     "purpose":"Evaluate learning recommendations and cross-domain skill transfer.",
     "evidence_routes":("/v1/unified-core/omega/learning/recommendation","/v1/unified-core/omega/transfer/evaluate"),
     "missing_evidence":("Skill replay, expiry, contamination checks, and retention tests remain necessary.",)},
    {"id":"sensorium","name":"Sensorium — multimodal grounding","maturity":"conditional",
     "purpose":"Connect available speech, image, and document perception surfaces.",
     "evidence_routes":("/v1/audio/transcribe","/v1/audio/providers","/v1/documents/analyze","/v1/images"),
     "missing_evidence":("Cross-modal grounding depends on configured providers, device permissions, and synchronized test data.",)},
    {"id":"discovery_engine","name":"Discovery Engine — bounded scientific research","maturity":"partial",
     "purpose":"Generate research-cycle proposals and evaluate reproducible experiments.",
     "evidence_routes":("/v1/unified-core/omega/research-cycle","/v1/unified-core/omega/research-cycle/evaluate","/v1/unified-core/omega/research-cycle/run-benchmarks"),
     "missing_evidence":("Hypotheses remain proposals until independent experiments reproduce the result.",)},
    {"id":"intelligence_genome","name":"Intelligence Genome — capability and dependency map","maturity":"partial",
     "purpose":"Expose this versioned map with live API route-registration evidence.",
     "evidence_routes":("/v1/unified-core/omega/genome/status","/v1/unified-core/omega/status","/v1/unified-core/status"),
     "missing_evidence":("Route registration is not an end-to-end test or proof of provider availability.",)},
)


def build_intelligence_genome(routes: Iterable[str]) -> dict:
    """Return a deterministic route-registration audit without external calls."""
    registered = set(routes)
    domains = []
    for item in CAPABILITY_GENOME:
        expected = list(item["evidence_routes"])
        present = [path for path in expected if path in registered]
        missing = [path for path in expected if path not in registered]
        coverage = len(present) / len(expected)
        registration_status = (
            "registered" if not missing else
            "partially_registered" if present else "unregistered"
        )
        domains.append({
            "id": item["id"], "name": item["name"], "maturity": item["maturity"],
            "purpose": item["purpose"],
            "registration_status": registration_status,
            "evidence": {
                "type": "api_route_registration_only",
                "expected_routes": expected, "registered_routes": present,
                "missing_routes": missing,
                "registered_route_count": len(present),
                "expected_route_count": len(expected),
                "route_coverage": round(coverage, 4),
            },
            "missing_evidence": list(item["missing_evidence"]),
            "end_to_end_verified": False,
        })
    counts = {state: sum(x["maturity"] == state for x in domains)
              for state in ("available", "partial", "conditional", "planned")}
    registration_counts = {
        state: sum(x["registration_status"] == state for x in domains)
        for state in ("registered", "partially_registered", "unregistered")
    }
    expected_route_set = {route for item in CAPABILITY_GENOME for route in item["evidence_routes"]}
    registered_route_set = expected_route_set.intersection(registered)
    expected_total = len(expected_route_set)
    registered_total = len(registered_route_set)
    return {
        "engine": "VERSAL OMEGA INTELLIGENCE GENOME", "version": GENOME_VERSION,
        "mode": "read_only_route_registration_audit", "domains": domains,
        "domain_count": len(domains), "maturity_counts": counts,
        "registration_counts": registration_counts,
        "route_coverage": round(registered_total / expected_total, 4),
        "registered_route_count": registered_total,
        "expected_route_count": expected_total,
        "checks": {
            "all_ten_domains_declared": len(domains) == 10,
            "provider_calls": 0, "paid_services_required": False,
            "production_modified": False, "model_weights_changed": False,
            "automatic_promotion": False,
        },
        "interpretation": (
            "Maturity is a conservative implementation estimate. Registered routes are "
            "not proof of end-to-end functionality, independent evaluation, or intelligence."
        ),
        "next_evidence_required": [
            "Per-domain unit and integration tests.",
            "Frozen-baseline comparisons on independent held-out tasks.",
            "Safety, robustness, latency, and resource-cost regression results.",
            "Independent review for subjective response-quality claims.",
        ],
    }
