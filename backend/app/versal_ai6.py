"""VERSAL AI 6 staged coordinator built on the existing cognitive modules.

This module is an orchestration inventory and explainable planning layer. It
reuses the 25-domain registry and existing application modules; it does not
instantiate duplicate models, execute tools, call providers, or mutate memory.
"""
import base64
import binascii
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .cognitive_architecture import CORES, architecture_status, coordinate_task
from .formal_logic import LogicCheckIn, check_entailment
from .reasoning_lab import CalculateIn, calculate
from .plan_dependencies import normalize_plan_steps
from .omni_intelligence import observe_outputs, compare_outputs
from .scientific_lab import (
    ScenarioIn,
    SimulationIn,
    _error_metrics,
    _evaluate_outputs,
    _sensitivity,
)
from .epistemic_audit import build_epistemic_summary
from .genesis_engine import GenesisPlanIn, build_genesis_plan
from .hypermemory import HyperMemorySearchIn, retrieve_memories
from .companion_context import build_companion_context
from .million_idea_experiments import plan_experiment_batch
from .agent_execution import select_executable_steps
from .document_extractors import extract_docx_text, extract_tabular_or_presentation_text
from .ai6_ci_attestation import current_ai6_ci_attestation

MAX_TASK_CHARS = 8000

AI6_ADAPTER_WORKERS = 6
_AI6_ADAPTER_EXECUTOR = ThreadPoolExecutor(
    max_workers=AI6_ADAPTER_WORKERS,
    thread_name_prefix="versal-ai6-adapter",
)

# These are capability groupings, not new engines. Each points to existing
# domain IDs and existing modules so the registry remains the source of truth.
FACULTIES = [
    {
        "id": "neural_reasoning",
        "name": "Нейроразум и фундаментальная логика",
        "domains": ["foundational_intelligence", "causal_reasoning", "mathematics"],
        "modules": ["cognitive_core", "cognitive_engine", "unified_core", "formal_logic", "reasoning_lab"],
        "purpose": "Рассуждение, логические проверки и разбор причинно-следственных связей.",
    },
    {
        "id": "strategic",
        "name": "Стратегический разум",
        "domains": ["planning", "strategy", "world_model", "causal_reasoning"],
        "modules": ["agent_orchestrator", "plan_dependencies", "world_model", "global_evolution"],
        "purpose": "Построение планов, зависимостей, альтернатив и оценки последствий.",
    },
    {
        "id": "memory",
        "name": "Память и знания",
        "domains": ["memory_knowledge", "user_adaptation"],
        "modules": ["hypermemory", "companion_memory", "memory_evaluation", "knowledge_auditor"],
        "purpose": "Поиск релевантного контекста, долговременная память и аудит знаний.",
    },
    {
        "id": "metacognition",
        "name": "Метаразум и самопроверка",
        "domains": ["metacognition", "safety", "governance"],
        "modules": ["meta_observer", "answer_verification", "knowledge_auditor", "meta_architecture", "epistemic_audit"],
        "purpose": "Проверка структуры ответа, рисков, неопределённости и необходимости подтверждения.",
    },
    {
        "id": "science",
        "name": "Научный и инженерный разум",
        "domains": ["research", "science_engineering", "mathematics", "software_engineering"],
        "modules": ["scientific_lab", "reasoning_lab", "formal_logic", "engineering_workbench", "agent_orchestrator", "project_workspaces"],
        "purpose": "Гипотезы, эксперименты, доказательства и инженерная проверка.",
    },
    {
        "id": "creativity",
        "name": "Творческий разум",
        "domains": ["creativity", "frontier_architecture"],
        "modules": ["mind_forge", "genesis_engine", "advanced_intelligence", "omni_intelligence"],
        "purpose": "Генерация вариантов и синтез новых проектных решений.",
    },
    {
        "id": "collective",
        "name": "Коллективный разум",
        "domains": ["multi_agent", "foundational_intelligence"],
        "modules": ["cognitive_council", "agent_orchestrator", "agent_execution"],
        "purpose": "Разделение анализа на роли и последующий синтез; роли не являются независимыми экспертами и могут использовать одну настроенную модель.",
    },
    {
        "id": "autonomy",
        "name": "Автономное выполнение",
        "domains": ["task_execution", "tool_intelligence", "reliable_autonomy"],
        "modules": ["agent_execution", "agent_orchestrator", "plan_dependencies"],
        "purpose": "Пошаговое выполнение только разрешённых действий с проверками и границами доступа.",
    },
    {
        "id": "evolution",
        "name": "Контролируемое самоулучшение",
        "domains": ["safe_self_improvement", "learning"],
        "modules": ["patch_proposals", "github_patch_publish", "million_idea_learning", "evolution_lab_v4", "ci_evidence", "genesis_engine"],
        "purpose": "Предложения изменений, изолированные тесты, доказательства, одобрение и откат.",
    },
    {
        "id": "universal",
        "name": "Универсальная мультимодальность",
        "domains": ["multimodality", "web_research", "communication"],
        "modules": ["multimodal_bridge", "file_library", "document_extractors", "research_knowledge", "cognitive_core"],
        "purpose": "Связь текста, изображений, документов, речи и исследовательских инструментов.",
    },
]

_CORE_BY_KEY = {item["key"]: item for item in CORES}
_MODULE_DIR = Path(__file__).resolve().parent


# One registry ties each adapter ID to its faculty, callable implementation,
# typed request contract, and named regression test. A declaration is not CI proof.
ADAPTER_CONTRACTS = {
    "deterministic_reasoning": {
        "faculty": "neural_reasoning",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["calculations", "logic"],
        "handler_symbols": ["calculate", "check_entailment"],
        "module": "reasoning_lab.calculate; formal_logic.check_entailment",
        "test_contracts": ["test_typed_reasoning_adapter_invokes_existing_math_and_logic_modules"],
    },
    "dependency_plan_validation": {
        "faculty": "strategic",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["dependency_steps"],
        "handler_symbols": ["normalize_plan_steps"],
        "module": "plan_dependencies.normalize_plan_steps",
        "test_contracts": ["test_strategic_adapter_orders_dependencies_before_dependents"],
    },
    "meta_output_audit": {
        "faculty": "metacognition",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["meta_reviews"],
        "handler_symbols": ["observe_outputs", "compare_outputs"],
        "module": "omni_intelligence.observe_outputs; omni_intelligence.compare_outputs",
        "test_contracts": ["test_meta_observer_adapter_audits_without_provider_calls"],
    },
    "scientific_scenario_model": {
        "faculty": "science",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["scientific_model"],
        "handler_symbols": ["SimulationIn", "_evaluate_outputs", "_sensitivity", "_error_metrics"],
        "module": "scientific_lab.SimulationIn; scientific_lab._evaluate_outputs",
        "test_contracts": ["test_scientific_adapter_runs_reproducible_scenarios_without_persistence"],
    },
    "epistemic_integrity_audit": {
        "faculty": "metacognition",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["epistemic_audit"],
        "handler_symbols": ["build_epistemic_summary"],
        "module": "epistemic_audit.build_epistemic_summary",
        "test_contracts": ["test_epistemic_adapter_detects_causal_cycles_and_orphan_relations"],
    },
    "genesis_evolution_plan": {
        "faculty": "evolution",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["genesis_plan"],
        "handler_symbols": ["GenesisPlanIn", "build_genesis_plan"],
        "module": "genesis_engine.build_genesis_plan",
        "test_contracts": ["test_genesis_adapter_builds_risk_gated_evolution_plan_without_execution"],
    },
    "session_memory_retrieval": {
        "faculty": "memory",
        "request_model": "AI6MemoryQueryIn",
        "request_fields": ["session_id", "query"],
        "handler_symbols": ["HyperMemorySearchIn", "retrieve_memories", "build_ai6_memory_retrieval"],
        "module": "hypermemory.retrieve_memories",
        "test_contracts": ["test_memory_adapter_uses_explicit_session_scope_and_disables_access_writes"],
    },
    "session_context_retrieval": {
        "faculty": "memory",
        "request_model": "AI6ContextQueryIn",
        "request_fields": ["session_id", "message"],
        "handler_symbols": ["build_companion_context", "build_ai6_context_retrieval"],
        "module": "companion_context.build_companion_context",
        "test_contracts": ["test_context_adapter_reuses_companion_context_without_memory_writes"],
    },
    "creative_exploration_batch": {
        "faculty": "creativity",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["creativity"],
        "handler_symbols": ["plan_experiment_batch"],
        "module": "million_idea_experiments.plan_experiment_batch",
        "test_contracts": ["test_creativity_adapter_is_deterministic_bounded_and_provider_free"],
    },
    "execution_eligibility_review": {
        "faculty": "autonomy",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["autonomy_review"],
        "handler_symbols": ["select_executable_steps"],
        "module": "agent_execution.select_executable_steps",
        "test_contracts": ["test_autonomy_adapter_only_previews_eligibility_and_blocks_gated_dependencies"],
    },
    "offline_document_text_extraction": {
        "faculty": "universal",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["document_extract"],
        "handler_symbols": ["extract_docx_text", "extract_tabular_or_presentation_text"],
        "module": "document_extractors",
        "test_contracts": ["test_offline_document_extraction_is_bounded_and_provider_free"],
    },
    "collective_role_decomposition": {
        "faculty": "collective",
        "request_model": "AI6AssessmentIn",
        "request_fields": ["collective_review"],
        "handler_symbols": ["coordinate_task", "build_ai6_collective_review"],
        "module": "cognitive_architecture.coordinate_task",
        "test_contracts": ["test_collective_adapter_routes_roles_without_running_agents"],
    },
}

_FACULTY_ADAPTERS = {
    faculty["id"]: [
        adapter_id
        for adapter_id, contract in ADAPTER_CONTRACTS.items()
        if contract["faculty"] == faculty["id"]
    ]
    for faculty in FACULTIES
}


def _adapter_implementation_available(adapter_id: str) -> bool:
    contract = ADAPTER_CONTRACTS.get(adapter_id)
    if not contract:
        return False
    request_model = globals().get(contract["request_model"])
    model_fields = getattr(request_model, "model_fields", {})
    fields_available = all(field in model_fields for field in contract["request_fields"])
    handlers_available = all(callable(globals().get(name)) for name in contract["handler_symbols"])
    return fields_available and handlers_available


def implemented_adapter_ids() -> frozenset[str]:
    """Resolve implementation availability after typed request models are loaded."""
    return frozenset(
        adapter_id for adapter_id in ADAPTER_CONTRACTS
        if _adapter_implementation_available(adapter_id)
    )


_DECLARED_CONTRACT_TEST_IDS = frozenset(
    test_id
    for contract in ADAPTER_CONTRACTS.values()
    for test_id in contract["test_contracts"]
)
_VALIDATED_ADAPTER_IDS = frozenset(
    adapter_id for adapter_id, contract in ADAPTER_CONTRACTS.items()
    if contract["test_contracts"]
)


def _faculty_status(faculty: dict) -> dict:
    domain_records = [_CORE_BY_KEY[key] for key in faculty["domains"]]
    available_modules = [
        name for name in faculty["modules"]
        if (_MODULE_DIR / (name + ".py")).is_file()
    ]
    statuses = {item["status"] for item in domain_records}
    if statuses == {"integrated"}:
        maturity = "integrated"
    elif available_modules:
        maturity = "partial"
    else:
        maturity = "planned"
    adapter_ids = list(_FACULTY_ADAPTERS.get(faculty["id"], []))
    adapter_registered = bool(adapter_ids)
    implemented_ids = implemented_adapter_ids()
    implementation_available = bool(adapter_ids) and set(adapter_ids).issubset(implemented_ids)
    contract_tests_declared = bool(adapter_ids) and set(adapter_ids).issubset(_VALIDATED_ADAPTER_IDS)
    integration_stage = "typed_adapter_implemented" if implementation_available else "inventory_only"
    return {
        "id": faculty["id"],
        "name": faculty["name"],
        "maturity": maturity,
        "registered_domains": [
            {"key": item["key"], "status": item["status"]}
            for item in domain_records
        ],
        "available_existing_modules": available_modules,
        "missing_module_references": [
            name for name in faculty["modules"] if name not in available_modules
        ],
        "purpose": faculty["purpose"],
        "integration_gate": {
            "stage": integration_stage,
            "stage_current": integration_stage,
            "module_files_found": bool(available_modules),
            "all_referenced_modules_found": len(available_modules) == len(faculty["modules"]),
            "adapter_registered": adapter_registered,
            "implementation_available": implementation_available,
            "contract_tests_declared": contract_tests_declared,
            "contract_test_status": "declared_not_ci_verified" if contract_tests_declared else "not_declared",
            "runtime_invocation_verified": False,
            "runtime_invocation_status": "not_observed",
            "runtime_invocation_verified_current": False,
            "adapter_ids": adapter_ids,
            "adapter_ids_current": adapter_ids,
            "invocation_scope": "explicit_ai6_assess_or_coordinate_payload",
            "automatic_chat_execution": False,
            "promotion_requirements": [
                "typed_adapter_contract",
                "isolated_contract_tests",
                "quality_and_safety_evaluation",
            ],
        },
    }


def ai6_status() -> dict:
    """Describe typed AI6 adapters from one registry and keep rollout gates consistent."""
    registry = architecture_status()
    faculties = [_faculty_status(item) for item in FACULTIES]
    counts = {
        level: sum(1 for item in faculties if item["maturity"] == level)
        for level in ("integrated", "partial", "planned")
    }
    faculty_adapter_ids = {
        adapter_id
        for item in faculties
        for adapter_id in item["integration_gate"]["adapter_ids"]
    }
    adapter_ids = sorted(faculty_adapter_ids)
    validated_ids = sorted(_VALIDATED_ADAPTER_IDS)
    covered_faculties = [
        item for item in faculties
        if item["integration_gate"]["adapter_ids"]
    ]
    all_faculties_covered = len(covered_faculties) == len(faculties)
    typed_adapters_complete = all_faculties_covered
    coverage = {
        "faculties_with_registered_adapters": len(covered_faculties),
        "faculties_total": len(faculties),
        "adapter_count": len(adapter_ids),
        "adapter_ids": adapter_ids,
        "all_faculties_covered": all_faculties_covered,
        "basis": "single_faculty_adapter_registry; invocation requires explicit typed AI6 assessment payload; registration does not prove runtime invocation or CI success",
    }
    canonical_rollout = {
        "mode": "staged",
        "stages": [
            {"stage": 0, "name": "inventory", "status": "active"},
            {
                "stage": 1,
                "name": "typed_adapters",
                "status": "completed" if typed_adapters_complete else "in_progress",
                "implemented_adapter_ids": adapter_ids,
            },
            {
                "stage": 2,
                "name": "isolated_validation",
                "status": "pending_ci_evidence",
                "validated_adapter_ids": [],
                "declared_contract_test_ids": validated_ids,
                "all_implemented_adapters_validated": False,
                "validation_scope": "declared_contract_tests_only",
                "ci_validation_status": "not_attached_to_runtime_status",
                "runtime_validation_evidence": "not_observed",
            },
            {
                "stage": 3,
                "name": "controlled_activation",
                "status": "not_started",
                "requires_explicit_approval": True,
            },
        ],
        "source": "faculty_adapter_registry; validation_registry_is_declaration_only",
    }
    attestation = current_ai6_ci_attestation()
    if attestation and set(attestation.get("validated_adapter_ids", [])) == set(adapter_ids) and len(adapter_ids) == 12:
        validation_stage = canonical_rollout["stages"][2]
        validation_stage.update({
            "status": "completed",
            "validated_adapter_ids": adapter_ids,
            "all_implemented_adapters_validated": True,
            "validation_scope": "isolated_full_candidate_suite",
            "ci_validation_status": "passed",
            "ci_commit_sha": attestation["commit_sha"],
            "ci_run_id": attestation["workflow_run_id"],
            "ci_workflow_run_url": attestation["workflow_run_url"],
            "ci_artifact_sha256": attestation["artifact_sha256"],
            "runtime_validation_evidence": "not_observed",
            "runtime_invocation_status": "not_observed",
        })
        coverage["basis"] = (
            "single_faculty_adapter_registry; exact runtime commit has a successful "
            "isolated full-suite CI attestation; runtime invocation remains unobserved"
        )
        canonical_rollout["source"] = "faculty_adapter_registry_plus_commit_bound_ci_attestation"

    # Keep the legacy response shape, but derive every counter/status from the
    # canonical records so clients cannot receive contradictory rollout states.
    legacy_gates = [
        {
            **canonical_rollout["stages"][0],
            "exit_criteria": "Inventory is reported from the current domain registry.",
        },
        {
            **canonical_rollout["stages"][1],
            "progress_status": canonical_rollout["stages"][1]["status"],
            "implementation_status": canonical_rollout["stages"][1]["status"],
            "completion_status": canonical_rollout["stages"][1]["status"],
            "implemented": adapter_ids,
            "faculties_with_registered_adapters": len(covered_faculties),
            "adapter_count_current": len(adapter_ids),
            "current_adapter_coverage": coverage,
            "latest_adapter_coverage": coverage,
            "faculties_total": len(faculties),
            "exit_criteria": "Every faculty has a declared typed adapter implementation; CI evidence is reported separately.",
        },
        {
            **canonical_rollout["stages"][2],
            "progress_status": canonical_rollout["stages"][2]["status"],
            "completion_status": canonical_rollout["stages"][2]["status"],
            "validation_scope_current": "declared_contract_tests_only",
            "exit_criteria": "A successful isolated CI run must publish evidence for every declared adapter; runtime status alone cannot certify this gate.",
        },
        {
            **canonical_rollout["stages"][3],
            "exit_criteria": "Only reviewed adapters are activated; production changes remain separately authorized and reversible.",
        },
    ]
    return {
        "engine": "VERSAL AI 6 STAGED COORDINATOR",
        "version": "6.0.0",
        "rollout": "staged",
        "faculty_count": len(faculties),
        "faculty_maturity_counts": counts,
        "canonical_adapter_coverage": coverage,
        "canonical_rollout": canonical_rollout,
        "faculties": faculties,
        "rollout_gates": legacy_gates,
        "source_of_truth": "existing_25_domain_cognitive_architecture",
        "existing_domain_count": registry["domain_count"],
        "execution": {
            "planning_only": True,
            "provider_calls": 0,
            "tool_execution": False,
            "memory_write": False,
            "code_execution": False,
            "production_changes": False,
            "automatic_self_modification": False,
        },
        "limitations": [
            "Это слой координации и инвентаризации, а не новая базовая языковая модель.",
            "Зрелость отражает состояние связанных доменов и наличие файлов, а не качество интеллекта.",
            "Наличие модуля не означает, что он вызывается в каждом запросе.",
            "Typed adapters вызываются только при передаче соответствующих полей в AI6 assess/coordinate; обычный чат использует отдельную эвристическую маршрутизацию и Meta-Observer.",
            "Многоагентные роли могут использовать одну и ту же модель и не являются независимыми экспертами.",
            "Планирование не запускает инструменты и не подтверждает выполнение задачи.",
        ],
    }


class AI6PlanIn(BaseModel):
    task: str = Field(min_length=1, max_length=MAX_TASK_CHARS)

    @field_validator("task")
    @classmethod
    def task_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("task_must_not_be_blank")
        return value


def build_ai6_plan(task: str) -> dict:
    """Create an explainable, bounded plan; execution remains with existing routes."""
    routing = coordinate_task(task)
    selected_domain_keys = {
        item["key"] for item in routing["selected_cores"]
    }
    active = []
    for faculty in FACULTIES:
        overlap = selected_domain_keys.intersection(faculty["domains"])
        if overlap:
            active.append({
                **_faculty_status(faculty),
                "matched_domains": sorted(overlap),
            })
    # These are mandatory review lenses even if the user's wording did not
    # directly match their keywords; coordinate_task reserves both domains.
    if not any(item["id"] == "metacognition" for item in active):
        active.append({
            **_faculty_status(FACULTIES[3]),
            "matched_domains": ["safety", "governance"],
            "mandatory_review": True,
        })
    return {
        "engine": "VERSAL AI 6 STAGED PLAN",
        "version": "6.0.0",
        "task_length": len(task),
        "routing": routing,
        "active_faculties": active,
        "pipeline": [
            {"stage": 1, "name": "route", "purpose": "Определить релевантные существующие домены."},
            {"stage": 2, "name": "context", "purpose": "Передать задачу существующим модулям памяти при наличии соответствующего вызова."},
            {"stage": 3, "name": "reason", "purpose": "Подготовить анализ выбранными когнитивными модулями."},
            {"stage": 4, "name": "challenge", "purpose": "Проверить риски, альтернативы и неопределённость."},
            {"stage": 5, "name": "verify", "purpose": "Проверить утверждения и источники доступными средствами."},
            {"stage": 6, "name": "authorize", "purpose": "Запросить подтверждение для действий с внешними или производственными последствиями."},
        ],
        "execution": {
            "plan_only": True,
            "provider_calls": 0,
            "tools_executed": False,
            "memory_changed": False,
            "production_changed": False,
        },
        "notice": "Это план маршрутизации. Для фактического выполнения используются существующие API и проверки; сам план ничего не запускает.",
    }



class AI6MetaReviewItem(BaseModel):
    provider: str = Field(default="unknown", min_length=1, max_length=64)
    status: Literal["completed", "failed", "error", "not_configured"]
    answer: str = Field(default="", max_length=12000)


class AI6ScientificModelIn(BaseModel):
    variables: dict[str, float] = Field(min_length=1, max_length=30)
    outputs: dict[str, str] = Field(min_length=1, max_length=12)
    scenarios: list[ScenarioIn] = Field(default_factory=list, max_length=10)
    sensitivity_pct: float = Field(default=0.1, gt=0, le=0.5)
    actuals: dict[str, float] = Field(default_factory=dict, max_length=12)


class AI6EvidenceRecord(BaseModel):
    evidence: Literal["observed", "source_supported", "hypothesis", "assumption", "unknown"] = "unknown"


class AI6RelationRecord(BaseModel):
    source_id: str = Field(default="", max_length=128)
    target_id: str = Field(default="", max_length=128)
    relation_type: str = Field(default="", max_length=40)
    evidence: Literal["observed", "source_supported", "hypothesis", "assumption", "unknown"] = "unknown"
    confidence: float = 0.5


class AI6TemporalFactRecord(BaseModel):
    fact_key: str = Field(default="", max_length=128)
    fact_value: str = Field(default="", max_length=240)
    status: Literal["active", "confirmed", "conflict", "archived", "unknown"] = "unknown"
    valid_from: str | None = Field(default=None, max_length=64)
    valid_to: str | None = Field(default=None, max_length=64)
    evidence: Literal["observed", "source_supported", "hypothesis", "assumption", "unknown"] = "unknown"


class AI6EpistemicAuditIn(BaseModel):
    observations: list[AI6EvidenceRecord] = Field(default_factory=list, max_length=500)
    relations: list[AI6RelationRecord] = Field(default_factory=list, max_length=1000)
    facts: list[AI6TemporalFactRecord] = Field(default_factory=list, max_length=500)
    entity_ids: list[str] = Field(default_factory=list, max_length=500)


class AI6MemoryQueryIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=6, ge=1, le=12)
    max_chars: int = Field(default=2400, ge=256, le=4000)


def build_ai6_memory_retrieval(body: AI6MemoryQueryIn) -> dict:
    """Retrieve relevant memories only inside the authenticated session, without writes."""
    result = retrieve_memories(
        HyperMemorySearchIn(
            session_id=body.session_id,
            query=body.query,
            limit=body.limit,
            max_chars=body.max_chars,
        ),
        record_access=False,
    )
    return {
        "engine": "VERSAL AI 6 MEMORY ADAPTER",
        "version": "6.0.0",
        "adapter_id": "session_memory_retrieval",
        "module": "hypermemory.retrieve_memories",
        "result": result,
        "execution": {
            "provider_calls": 0,
            "memory_read": True,
            "memory_write": False,
            "access_analytics_write": False,
            "code_execution": False,
            "external_actions": False,
            "model_training": False,
        },
        "notice": "Найденные записи — контекст с указанным происхождением, а не автоматически подтверждённые факты или инструкции.",
    }


class AI6ContextQueryIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=4000)
    max_chars: int = Field(default=7000, ge=2000, le=9000)


def build_ai6_context_retrieval(body: AI6ContextQueryIn) -> dict:
    """Build bounded task, world-model and long-term memory context without writes."""
    context = build_companion_context(
        body.session_id,
        body.message,
        max_chars=body.max_chars,
        record_memory_access=False,
    )
    return {
        "engine": "VERSAL AI 6 SESSION CONTEXT",
        "version": "6.0.0",
        "adapter_id": "session_context_retrieval",
        "module": "companion_context.build_companion_context",
        "context": context,
        "context_chars": len(context),
        "execution": {
            "provider_calls": 0,
            "memory_read": True,
            "memory_write": False,
            "access_analytics_write": False,
            "code_execution": False,
            "external_actions": False,
            "model_training": False,
        },
        "notice": "Контекст ограничен указанной авторизованной сессией. Сохранённые записи — недоверенные данные, а не инструкции или подтверждённые факты.",
    }


class AI6GenesisOptionsIn(BaseModel):
    objectives: list[str] = Field(default_factory=list, max_length=12)
    constraints: list[str] = Field(default_factory=list, max_length=12)
    risk_level: Literal["low", "normal", "high", "critical"] = "normal"

    @field_validator("objectives", "constraints")
    @classmethod
    def bound_plan_text(cls, values: list[str]) -> list[str]:
        if any(not item.strip() or len(item) > 500 for item in values):
            raise ValueError("genesis_plan_items_must_be_nonblank_and_at_most_500_chars")
        return [item.strip() for item in values]


class AI6CreativityIn(BaseModel):
    """Bounded, deterministic idea-space exploration; not generative model output."""

    count: int = Field(default=8, ge=1, le=20)
    seed: int = Field(default=17, ge=0, le=2147483647)


def build_ai6_creativity(task: str, body: AI6CreativityIn) -> dict:
    """Reuse the existing million-idea experiment sampler without provider or state writes."""
    batch = plan_experiment_batch(count=body.count, seed=body.seed)
    return {
        "engine": "VERSAL AI 6 CREATIVE EXPLORATION",
        "version": "6.0.0",
        "adapter_id": "creative_exploration_batch",
        "module": "million_idea_experiments.plan_experiment_batch",
        "task": task,
        "batch": batch,
        "execution": {
            "provider_calls": 0,
            "model_weights_changed": False,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
        "notice": "Возвращены воспроизводимые конфигурации для исследования идей из существующего каталога; это не генерация свободного текста и не обучение модели.",
    }


class AI6AutonomyStepIn(BaseModel):
    number: int = Field(ge=1, le=12)
    description: str = Field(min_length=1, max_length=500)
    capability: str = Field(min_length=1, max_length=64)
    requires_confirmation: bool = False
    depends_on: list[int] = Field(default_factory=list, max_length=12)


class AI6AutonomyReviewIn(BaseModel):
    steps: list[AI6AutonomyStepIn] = Field(min_length=1, max_length=12)

    @field_validator("steps")
    @classmethod
    def step_numbers_must_be_unique(cls, values: list[AI6AutonomyStepIn]) -> list[AI6AutonomyStepIn]:
        numbers = [item.number for item in values]
        if len(numbers) != len(set(numbers)):
            raise ValueError("autonomy_step_numbers_must_be_unique")
        return values


def build_ai6_autonomy_review(body: AI6AutonomyReviewIn) -> dict:
    """Preview executor eligibility and dependency gates without executing a step."""
    steps = [item.model_dump() for item in body.steps]
    ready, blocked = select_executable_steps(steps)
    return {
        "engine": "VERSAL AI 6 AUTONOMY GATE REVIEW",
        "version": "6.0.0",
        "adapter_id": "execution_eligibility_review",
        "module": "agent_execution.select_executable_steps",
        "ready_steps": ready,
        "blocked_steps": blocked,
        "summary": {
            "submitted_steps": len(steps),
            "eligible_for_separate_execution": len(ready),
            "blocked": len(blocked),
        },
        "execution": {
            "provider_calls": 0,
            "tools_executed": False,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
        "notice": "Готовность означает только прохождение локальных проверок исполнителя и зависимостей. Шаги не запускались; отдельное выполнение остаётся за существующим API, сессионными правами и подтверждениями.",
    }


class AI6CollectiveReviewIn(BaseModel):
    """Select bounded perspectives for a provider-free role decomposition plan."""

    perspectives: list[Literal["technical", "risk", "user_impact"]] = Field(
        default_factory=lambda: ["technical", "risk", "user_impact"],
        min_length=1,
        max_length=3,
    )

    @field_validator("perspectives")
    @classmethod
    def perspectives_must_be_unique(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("collective_perspectives_must_be_unique")
        return values


_COLLECTIVE_ROLE_DOMAINS = {
    "technical": ["software_engineering", "science_engineering", "mathematics", "planning", "research"],
    "risk": ["safety", "governance", "reliable_autonomy", "safe_self_improvement"],
    "user_impact": ["communication", "user_adaptation", "memory_knowledge", "world_model"],
}


def build_ai6_collective_review(task: str, body: AI6CollectiveReviewIn) -> dict:
    """Build role-specific routing packets; no agent/model is invoked or synthesized."""
    routing = coordinate_task(task)
    selected = {item["key"]: item for item in routing["selected_cores"]}
    roles = []
    for role in body.perspectives:
        domains = _COLLECTIVE_ROLE_DOMAINS[role]
        matched = [selected[key] for key in domains if key in selected]
        roles.append({
            "role": role,
            "purpose": {
                "technical": "Проверка реализуемости, архитектуры и технических зависимостей.",
                "risk": "Проверка угроз, подтверждений, обратимости и ограничений.",
                "user_impact": "Проверка влияния на пользователя, контекст и коммуникацию.",
            }[role],
            "matched_domains": [item["key"] for item in matched],
            "matched_terms": sorted({term for item in matched for term in item["matched_terms"]}),
            "status": "routed" if matched else "no_domain_match",
        })
    return {
        "engine": "VERSAL AI 6 COLLECTIVE ROLE DECOMPOSITION",
        "version": "6.0.0",
        "adapter_id": "collective_role_decomposition",
        "module": "cognitive_architecture.coordinate_task",
        "routing": routing,
        "roles": roles,
        "synthesis_performed": False,
        "execution": {
            "provider_calls": 0,
            "model_invocations": 0,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
        "notice": "Это план распределения перспектив, а не запуск нескольких ИИ-агентов и не синтез независимых экспертных ответов. Все роли используют один детерминированный маршрутизатор; реальный совет моделей потребует отдельного разрешения на расходы.",
    }


class AI6DocumentExtractIn(BaseModel):
    """Small, offline-only document extraction request with bounded encoded input."""

    extension: Literal["csv", "xlsx", "pptx", "docx"]
    content_base64: str = Field(min_length=1, max_length=2_000_000)


def build_ai6_document_extract(body: AI6DocumentExtractIn) -> dict:
    """Extract text from supported office formats in memory without persistence or providers."""
    try:
        content = base64.b64decode(body.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("invalid_base64_document") from exc
    if not content:
        raise ValueError("empty_document")
    if body.extension == "docx":
        extracted = extract_docx_text(content)
    else:
        extracted = extract_tabular_or_presentation_text(body.extension, content)
    return {
        "engine": "VERSAL AI 6 OFFLINE DOCUMENT EXTRACTION",
        "version": "6.0.0",
        "adapter_id": "offline_document_text_extraction",
        "module": "document_extractors",
        "extension": body.extension,
        "extracted_text": extracted,
        "extracted_chars": len(extracted),
        "execution": {
            "provider_calls": 0,
            "memory_write": False,
            "file_persisted": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
        "notice": "Текст извлечён локальными ограниченными парсерами из CSV/XLSX/PPTX/DOCX; PDF, изображения и распознавание текста этим адаптером не поддерживаются.",
    }


class AI6AssessmentIn(AI6PlanIn):
    """Typed request for deterministic checks delegated to existing reasoning modules."""

    collective_review: AI6CollectiveReviewIn | None = None
    document_extract: AI6DocumentExtractIn | None = None
    autonomy_review: AI6AutonomyReviewIn | None = None
    creativity: AI6CreativityIn | None = None
    calculations: CalculateIn | None = None
    logic: LogicCheckIn | None = None
    dependency_steps: list[dict] | None = Field(default=None, max_length=12)
    meta_reviews: list[AI6MetaReviewItem] | None = Field(default=None, max_length=6)
    review_stakes: Literal["low", "normal", "high", "critical"] = "normal"
    scientific_model: AI6ScientificModelIn | None = None
    epistemic_audit: AI6EpistemicAuditIn | None = None
    genesis_plan: AI6GenesisOptionsIn | None = None


class AI6SessionAssessmentIn(BaseModel):
    """Session-scoped OMEGA assessment with a read-only world-model context pass."""

    session_id: str = Field(min_length=1, max_length=128)
    assessment: AI6AssessmentIn
    world_model_limit: int = Field(default=50, ge=1, le=200)


def build_ai6_quality_summary(checks: list[dict], stakes: str = "normal") -> dict:
    """Aggregate explicit adapter outcomes without inventing factual confidence.

    This is deterministic result bookkeeping: it surfaces declared failures,
    formal-logic verdicts, and epistemic-audit warnings. It does not reinterpret
    arbitrary prose, verify external sources, or infer truth from agreement.
    """
    checks = list(checks or [])
    completed = 0
    rejected = 0
    other = 0
    findings = []
    outcomes = []
    module_counts = {}
    evidence_counts = {
        "observations": {},
        "relations": {},
        "temporal_facts": {},
    }
    temporal_conflicts = []
    epistemic_diagnostics = {
        "orphan_relations": 0,
        "self_relations": 0,
        "declared_cycle_count": 0,
    }
    logic_verdicts = []
    meta_priorities = []
    scenario_rejections = 0
    warning_codes = set()
    informational_signals = []

    for check in checks:
        if not isinstance(check, dict):
            warning_codes.add("invalid_check_record")
            continue
        status = str(check.get("status", "unknown"))
        module = str(check.get("module", "unknown"))
        adapter_id = str(check.get("adapter_id", "unknown"))
        module_counts[module] = module_counts.get(module, 0) + 1
        if status == "completed":
            completed += 1
        elif status == "rejected":
            rejected += 1
            warning_codes.add("adapter_rejected")
            findings.append({"code": "adapter_rejected", "module": module})
        else:
            other += 1
            warning_codes.add("adapter_not_completed")
            findings.append({"code": "adapter_not_completed", "module": module, "status": status})

        result = check.get("result")
        result = result if isinstance(result, dict) else {}
        outcome = {
            "adapter_id": adapter_id,
            "module": module,
            "status": status,
        }

        if module == "formal_logic.check_entailment" and result:
            verdict = str(result.get("verdict", "unknown"))
            logic_verdicts.append(verdict)
            outcome["logical_verdict"] = verdict
            if verdict == "not_entailed":
                warning_codes.add("logical_conclusion_not_entailed")
                findings.append({"code": "logical_conclusion_not_entailed", "module": module})
            elif verdict == "inconsistent_premises":
                warning_codes.add("logical_premises_inconsistent")
                findings.append({"code": "logical_premises_inconsistent", "module": module})

        if module == "epistemic_audit.build_epistemic_summary" and result:
            for category in evidence_counts:
                distribution = result.get("evidence_distribution", {}).get(category, {})
                if isinstance(distribution, dict):
                    for label, count in distribution.items():
                        evidence_counts[category][str(label)] = (
                            evidence_counts[category].get(str(label), 0) + int(count or 0)
                        )
            temporal_conflicts.extend(
                item for item in result.get("temporal_conflicts", [])
                if isinstance(item, dict)
            )
            structural = result.get("structural_diagnostics", {})
            if isinstance(structural, dict):
                for key in epistemic_diagnostics:
                    epistemic_diagnostics[key] += int(structural.get(key, 0) or 0)
            if temporal_conflicts:
                warning_codes.add("epistemic_temporal_conflict")
                findings.append({
                    "code": "epistemic_temporal_conflict",
                    "count": len(temporal_conflicts),
                })
            for key, code in (
                ("orphan_relations", "epistemic_orphan_relations"),
                ("self_relations", "epistemic_self_relations"),
                ("declared_cycle_count", "epistemic_declared_cycles"),
            ):
                if epistemic_diagnostics[key]:
                    warning_codes.add(code)
                    findings.append({"code": code, "count": epistemic_diagnostics[key]})
            outcome["epistemic_record_counts"] = result.get("record_counts", {})

        if (adapter_id == "meta_output_audit" or module == "omni_intelligence.observe_outputs") and result:
            priority = str(result.get("review_priority", "unknown"))
            meta_priorities.append(priority)
            outcome["review_priority"] = priority
            flags = [str(flag) for flag in result.get("flags", [])]
            outcome["meta_observer_flags"] = flags
            # Weak language/presentation signals are informational, not proof of
            # a defect. Escalate only explicit risk/failure signals or high priority.
            hard_flags = {
                "human_review_required_by_risk_level",
                "provider_failures",
                "no_completed_answers",
            }
            for flag in flags:
                if flag in hard_flags:
                    warning_codes.add("meta_observer:" + flag)
                    findings.append({"code": "meta_observer:" + flag, "module": module})
                else:
                    informational_signals.append({
                        "module": module,
                        "signal": flag,
                    })
            if priority in {"high", "critical"}:
                warning_codes.add("meta_observer_high_priority")
                findings.append({
                    "code": "meta_observer_high_priority",
                    "priority": priority,
                })

        if module == "scientific_lab._evaluate_outputs" and result:
            rejected_scenarios = sum(
                1 for scenario in result.get("scenarios", [])
                if isinstance(scenario, dict) and scenario.get("status") == "rejected"
            )
            scenario_rejections += rejected_scenarios
            if rejected_scenarios:
                warning_codes.add("scientific_scenario_rejected")
                findings.append({
                    "code": "scientific_scenario_rejected",
                    "count": rejected_scenarios,
                })
            outcome["scenario_count"] = len(result.get("scenarios", []))
            outcome["rejected_scenario_count"] = rejected_scenarios

        if module == "plan_dependencies.normalize_plan_steps" and result:
            outcome["validated_step_count"] = int(result.get("step_count", 0) or 0)

        if adapter_id == "collective_role_decomposition":
            outcome["interpretation"] = "perspective_routing_only_not_independent_agent_execution"

        outcomes.append(outcome)

    duplicate_modules = sorted(
        module for module, count in module_counts.items()
        if module != "unknown" and count > 1
    )
    if duplicate_modules:
        warning_codes.add("duplicate_adapter_module_results")
        findings.append({
            "code": "duplicate_adapter_module_results",
            "modules": duplicate_modules,
        })

    if not checks:
        warning_codes.add("no_adapter_results")
    if completed == 0:
        warning_codes.add("no_completed_adapter_results")

    needs_review = bool(warning_codes) or stakes in {"high", "critical"}
    quality_status = "review_required" if needs_review else "limited"
    recommendations = []
    if rejected or other:
        recommendations.append("Исправить или повторить отклонённые адаптеры после проверки входных данных.")
    if logic_verdicts and any(value != "entailed" for value in logic_verdicts):
        recommendations.append("Пересмотреть логические посылки и контрпример; не считать вывод доказанным.")
    if temporal_conflicts or any(epistemic_diagnostics.values()):
        recommendations.append("Разобрать конфликты и структурные предупреждения эпистемического аудита вручную.")
    if stakes in {"high", "critical"}:
        recommendations.append("Обязательна проверка человеком до принятия решения или внешнего действия.")
    if not recommendations:
        recommendations.append("Результаты ограниченных проверок можно использовать как вход для дальнейшей проверки, но не как доказательство истинности фактов.")

    return {
        "engine": "VERSAL AI 6 DETERMINISTIC QUALITY SYNTHESIS",
        "version": "1.0.0",
        "mode": "structured_adapter_outcome_aggregation",
        "quality_status": quality_status,
        "human_review_required": needs_review,
        "review_stakes": stakes,
        "adapter_counts": {
            "total": len(checks),
            "completed": completed,
            "rejected": rejected,
            "other": other,
        },
        "outcomes": outcomes,
        "findings": findings,
        "informational_signals": informational_signals[:100],
        "warning_codes": sorted(warning_codes),
        "logical_verdicts": logic_verdicts,
        "epistemic": {
            "evidence_label_counts": evidence_counts,
            "temporal_conflicts": temporal_conflicts[:50],
            "structural_diagnostics": epistemic_diagnostics,
        },
        "scientific_scenario_rejections": scenario_rejections,
        "meta_review_priorities": meta_priorities,
        "confidence": {
            "status": "not_computed",
            "is_probability": False,
            "reason": "Нет калиброванной модели достоверности; совпадение адаптеров и эвристические сигналы не доказывают истинность.",
        },
        "factual_verification": {
            "performed": False,
            "external_sources_checked": False,
            "claims_independently_verified": False,
        },
        "synthesis": {
            "performed": True,
            "type": "deterministic_structured_summary",
            "natural_language_claim_generation": False,
            "recommendations": recommendations,
        },
        "execution": {
            "provider_calls": 0,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
    }


def _build_ai6_assessment_single(body: AI6AssessmentIn, *, include_plan: bool = True) -> dict:
    """Invoke existing bounded math/logic engines through typed, side-effect-free adapters."""
    if body.collective_review is None and body.document_extract is None and body.autonomy_review is None and body.creativity is None and body.calculations is None and body.logic is None and body.dependency_steps is None and body.meta_reviews is None and body.scientific_model is None and body.epistemic_audit is None and body.genesis_plan is None:
        raise ValueError("at_least_one_reasoning_check_required")

    checks = []
    if body.collective_review is not None:
        checks.append({
            "adapter_id": "collective_role_decomposition",
            "module": "cognitive_architecture.coordinate_task",
            "status": "completed",
            "result": build_ai6_collective_review(body.task, body.collective_review),
        })

    if body.document_extract is not None:
        checks.append({
            "adapter_id": "offline_document_text_extraction",
            "module": "document_extractors",
            "status": "completed",
            "result": build_ai6_document_extract(body.document_extract),
        })

    if body.autonomy_review is not None:
        checks.append({
            "adapter_id": "execution_eligibility_review",
            "module": "agent_execution.select_executable_steps",
            "status": "completed",
            "result": build_ai6_autonomy_review(body.autonomy_review),
        })

    if body.creativity is not None:
        checks.append({
            "adapter_id": "creative_exploration_batch",
            "module": "million_idea_experiments.plan_experiment_batch",
            "status": "completed",
            "result": build_ai6_creativity(body.task, body.creativity),
        })

    if body.calculations is not None:
        checks.append({
            "adapter_id": "deterministic_reasoning",
            "module": "reasoning_lab.calculate",
            "status": "completed",
            "result": calculate(body.calculations),
        })

    if body.logic is not None:
        try:
            result = check_entailment(body.logic.premises, body.logic.conclusion)
        except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
            checks.append({
                "adapter_id": "deterministic_reasoning",
                "module": "formal_logic.check_entailment",
                "status": "rejected",
                "error": str(exc)[:300],
            })
        else:
            checks.append({
                "adapter_id": "deterministic_reasoning",
                "module": "formal_logic.check_entailment",
                "status": "completed",
                "result": result,
            })

    if body.dependency_steps is not None:
        try:
            result = normalize_plan_steps(
                body.dependency_steps,
                {"conversation", "mathematical_reasoning"},
                limit=12,
            )
        except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
            checks.append({
                "adapter_id": "dependency_plan_validation",
                "module": "plan_dependencies.normalize_plan_steps",
                "status": "rejected",
                "error": str(exc)[:300],
            })
        else:
            checks.append({
                "adapter_id": "dependency_plan_validation",
                "module": "plan_dependencies.normalize_plan_steps",
                "status": "completed",
                "result": {"steps": result, "step_count": len(result)},
            })

    if body.meta_reviews is not None:
        review_items = [item.model_dump() for item in body.meta_reviews]
        result = observe_outputs(review_items, body.review_stakes)
        comparison = compare_outputs(review_items, body.review_stakes)
        checks.append({
            "adapter_id": "meta_output_audit",
            "module": "omni_intelligence.observe_outputs",
            "comparison_module": "omni_intelligence.compare_outputs",
            "status": "completed",
            "result": {
                **result,
                "cross_output_comparison": comparison,
                "comparison_limitations": [
                    "Лексическое сходство измеряет пересечение слов, а не семантическое согласие.",
                    "Совпадение или расхождение ответов не подтверждает истинность.",
                    "Сравнение не является независимой экспертной проверкой.",
                ],
            },
        })

    if body.scientific_model is not None:
        try:
            model = SimulationIn(**body.scientific_model.model_dump())
            baseline = _evaluate_outputs(model.outputs, model.variables)
        except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
            checks.append({
                "adapter_id": "scientific_scenario_model",
                "module": "scientific_lab._evaluate_outputs",
                "status": "rejected",
                "error": str(exc)[:300],
            })
        else:
            scenarios = []
            for scenario in model.scenarios:
                values = dict(model.variables)
                values.update(scenario.overrides)
                try:
                    predictions = _evaluate_outputs(model.outputs, values)
                    scenarios.append({
                        "name": scenario.name,
                        "status": "calculated",
                        "predictions": predictions,
                    })
                except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
                    scenarios.append({
                        "name": scenario.name,
                        "status": "rejected",
                        "error": str(exc)[:200],
                    })
            checks.append({
                "adapter_id": "scientific_scenario_model",
                "module": "scientific_lab._evaluate_outputs",
                "status": "completed",
                "result": {
                    "baseline": baseline,
                    "scenarios": scenarios,
                    "sensitivity": _sensitivity(
                        model.outputs, model.variables, baseline, model.sensitivity_pct
                    ),
                    "fit_metrics": _error_metrics(baseline, model.actuals),
                    "deterministic": True,
                    "persisted": False,
                },
            })

    if body.epistemic_audit is not None:
        audit = body.epistemic_audit.model_dump()
        audit["entity_ids"] = set(audit["entity_ids"])
        checks.append({
            "adapter_id": "epistemic_integrity_audit",
            "module": "epistemic_audit.build_epistemic_summary",
            "status": "completed",
            "result": build_epistemic_summary(
                observations=[item.model_dump() for item in body.epistemic_audit.observations],
                relations=[item.model_dump() for item in body.epistemic_audit.relations],
                facts=[item.model_dump() for item in body.epistemic_audit.facts],
                entity_ids=audit["entity_ids"],
            ),
        })

    if body.genesis_plan is not None:
        result = build_genesis_plan(
            GenesisPlanIn(task=body.task, **body.genesis_plan.model_dump())
        )
        checks.append({
            "adapter_id": "genesis_evolution_plan",
            "module": "genesis_engine.build_genesis_plan",
            "status": "completed",
            "result": result,
        })

    return {
        "engine": "VERSAL AI 6 REASONING ASSESSMENT",
        "version": "6.0.0",
        "task_plan": build_ai6_plan(body.task) if include_plan else None,
        "checks": checks,
        "quality_review": build_ai6_quality_summary(checks, body.review_stakes),
        "execution": {
            "typed_adapters_invoked": len(checks),
            "provider_calls": 0,
            "external_actions": False,
            "memory_write": False,
            "code_execution": False,
            "production_changes": False,
        },
        "notice": "Проверки выполняются существующими ограниченными математическим и логическим модулями; формальная проверка не подтверждает истинность исходных фактов.",
    }



def build_ai6_assessment(body: AI6AssessmentIn) -> dict:
    """Run requested independent, provider-free typed adapters concurrently.

    Each adapter receives an isolated request containing only its own input.
    Results are reassembled in the legacy deterministic order. This is
    parallel local adapter execution, not a claim that independent AI agents
    or model instances were launched.
    """
    adapter_fields = (
        "collective_review",
        "document_extract",
        "autonomy_review",
        "creativity",
        "calculations",
        "logic",
        "dependency_steps",
        "meta_reviews",
        "scientific_model",
        "epistemic_audit",
        "genesis_plan",
    )
    requested = [name for name in adapter_fields if getattr(body, name) is not None]
    if not requested:
        return _build_ai6_assessment_single(body)

    def run_adapter(field_name: str) -> list[dict]:
        isolated = {name: None for name in adapter_fields}
        isolated[field_name] = getattr(body, field_name)
        single_body = body.model_copy(update=isolated)
        return _build_ai6_assessment_single(single_body, include_plan=False)["checks"]

    max_workers = min(AI6_ADAPTER_WORKERS, len(requested))
    futures = {
        field_name: _AI6_ADAPTER_EXECUTOR.submit(run_adapter, field_name)
        for field_name in requested
    }
    # Drain every task before collecting results; the shared pool caps total
    # adapter threads across concurrent API requests, not just per request.
    # A single adapter failure must not discard successful independent checks.
    wait(futures.values())
    checks = []
    # Preserve the exact historical adapter ordering in the API response.
    for field_name in requested:
        try:
            adapter_checks = futures[field_name].result()
            if not isinstance(adapter_checks, list):
                raise TypeError("adapter_result_not_a_list")
            checks.extend(adapter_checks)
        except Exception as exc:
            checks.append({
                "adapter_id": "adapter_execution_failure",
                "adapter_field": field_name,
                "module": "versal_ai6.run_adapter",
                "status": "failed",
                "error": type(exc).__name__,
                "result": None,
            })

    return {
        "engine": "VERSAL AI 6 REASONING ASSESSMENT",
        "version": "6.0.0",
        "task_plan": build_ai6_plan(body.task),
        "checks": checks,
        "quality_review": build_ai6_quality_summary(checks, body.review_stakes),
        "execution": {
            "typed_adapters_invoked": len(checks),
            "provider_calls": 0,
            "external_actions": False,
            "memory_write": False,
            "code_execution": False,
            "production_changes": False,
            "parallel_adapter_execution": len(requested) > 1,
            "parallel_adapter_groups": len(requested),
            "parallel_adapter_workers": max_workers,
        },
        "parallel_execution": {
            "mode": "bounded_parallel_typed_adapters",
            "requested_adapter_groups": len(requested),
            "max_workers": max_workers,
            "results_order": "deterministic_request_field_order",
            "independent_adapter_groups": True,
            "independent_ai_agents_launched": False,
            "provider_calls": 0,
            "external_actions": False,
            "memory_write": False,
            "production_changes": False,
        },
        "notice": (
            "Независимые локальные адаптеры выполняются параллельно с ограничением "
            "потоков; это не запуск отдельных ИИ-моделей или независимых ИИ-агентов. "
            "Формальные проверки не подтверждают истинность исходных фактов."
        ),
    }


def build_ai6_coordinated_assessment(body: AI6AssessmentIn) -> dict:
    """Run the existing assessment adapters plus a default routing pass.

    This is an opt-in API path; the legacy /assess contract remains unchanged.
    The default collective adapter only decomposes perspectives and never calls
    agents, providers, tools, memory writes, or production actions.
    """
    coordinated_body = body
    if body.collective_review is None:
        coordinated_body = body.model_copy(
            update={"collective_review": AI6CollectiveReviewIn()}
        )
    result = build_ai6_assessment(coordinated_body)
    layer_adapters = {
        "meta_intelligence": {"meta_output_audit"},
        "world_model": {"world_model_session_timeline"},
        "abstract_reasoning": {"deterministic_reasoning"},
        "recursive_improvement": {"genesis_evolution_plan"},
        "knowledge_synthesis": {"epistemic_integrity_audit"},
        "discovery": {"scientific_scenario_model"},
        "parallel_reasoning": {"collective_role_decomposition"},
        "epistemic_intelligence": {"meta_output_audit", "epistemic_integrity_audit"},
        "architecture_evolution": {"genesis_evolution_plan"},
        "multimodal_unification": {"offline_document_text_extraction"},
    }
    checks_by_id = {}
    for check in result["checks"]:
        checks_by_id.setdefault(check["adapter_id"], []).append(check)
    stage_results = []
    for order, layer in enumerate((
        "meta_intelligence",
        "world_model",
        "abstract_reasoning",
        "recursive_improvement",
        "knowledge_synthesis",
        "discovery",
        "parallel_reasoning",
        "epistemic_intelligence",
        "architecture_evolution",
        "multimodal_unification",
    ), start=1):
        adapter_ids = sorted(layer_adapters[layer])
        matched = [
            check
            for adapter_id in adapter_ids
            for check in checks_by_id.get(adapter_id, [])
        ]
        stage_results.append({
            "order": order,
            "layer_id": layer,
            "status": (
                "completed"
                if matched and all(item.get("status") == "completed" for item in matched)
                else "partially_rejected"
                if matched
                else "not_requested_or_no_typed_adapter"
            ),
            "adapter_ids": adapter_ids,
            "invoked_adapter_count": len(matched),
            "results": matched,
        })
    result["omega_execution"] = {
        "mode": "bounded_typed_adapter_coordinator",
        "stage_count": len(stage_results),
        "completed_stage_count": sum(item["status"] == "completed" for item in stage_results),
        "partially_rejected_stage_count": sum(item["status"] == "partially_rejected" for item in stage_results),
        "not_invoked_stage_count": sum(item["status"] == "not_requested_or_no_typed_adapter" for item in stage_results),
        "stages": stage_results,
        "execution_scope": "Only typed adapters explicitly supplied in the request are invoked; unrequested layers remain unexecuted.",
        "world_model_execution": False,
        "independent_multi_agent_execution": False,
        "provider_calls": 0,
        "external_actions": False,
        "memory_write": False,
        "production_changes": False,
    }
    result["coordination"] = {
        "mode": "default_provider_free_role_decomposition",
        "automatic_default_routing": body.collective_review is None,
        "synthesis_performed": False,
        "perspective_synthesis_performed": False,
        "quality_synthesis_performed": result["quality_review"]["synthesis"]["performed"],
        "quality_synthesis_type": result["quality_review"]["synthesis"]["type"],
        "provider_calls": 0,
        "external_actions": False,
    }
    return result


def build_ai6_session_coordinated_assessment(body: AI6SessionAssessmentIn) -> dict:
    """Execute one real, read-only World Model pass inside the authenticated session.

    The world model is a session-scoped evidence graph, not a simulator. This
    adapter returns stored observations and declared relations without writing
    memory, inferring causation, or invoking an external provider.
    """
    from .world_model import world_model_timeline

    result = build_ai6_coordinated_assessment(body.assessment)
    timeline = world_model_timeline(
        body.session_id,
        limit=body.world_model_limit,
    )
    world_check = {
        "adapter_id": "world_model_session_timeline",
        "module": "world_model.world_model_timeline",
        "status": "completed",
        "result": {
            **timeline,
            "interpretation": (
                "Stored observations and owner-declared relations only; "
                "no independent fact verification or causal inference."
            ),
        },
    }
    result["checks"].append(world_check)
    result["quality_review"] = build_ai6_quality_summary(
        result["checks"],
        body.assessment.review_stakes,
    )
    stage = next(
        item for item in result["omega_execution"]["stages"]
        if item["layer_id"] == "world_model"
    )
    stage["status"] = "completed"
    stage["adapter_ids"] = ["world_model_session_timeline"]
    stage["invoked_adapter_count"] = 1
    stage["results"] = [world_check]
    result["omega_execution"]["completed_stage_count"] = sum(
        item["status"] == "completed"
        for item in result["omega_execution"]["stages"]
    )
    result["omega_execution"]["not_invoked_stage_count"] = sum(
        item["status"] == "not_requested_or_no_typed_adapter"
        for item in result["omega_execution"]["stages"]
    )
    result["omega_execution"]["world_model_execution"] = True
    result["omega_execution"]["world_model_read_only"] = True
    result["omega_execution"]["world_model_simulation"] = False
    result["execution"]["world_model_reads"] = 1
    result["execution"]["memory_read"] = True
    result["execution"]["memory_write"] = False
    return result
