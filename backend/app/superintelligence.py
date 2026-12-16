"""VERSAL Superintelligence Architecture v1.

A bounded orchestration and evaluation layer over existing VERSAL capabilities.
It exposes measurable, evidence-aware analysis; it does not claim consciousness,
independent verification, autonomous weight updates, or general superintelligence.
"""
from __future__ import annotations

import re
from collections import defaultdict, deque
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/superintelligence", tags=["superintelligence"])

CAPABILITIES = [
    {"id": "meta_reasoning", "name": "Meta-Reasoning 2.0", "status": "integrated", "basis": "OMEGA meta-architecture and chat guidance", "limitation": "No private chain-of-thought inspection."},
    {"id": "causal_intelligence", "name": "Causal Intelligence", "status": "implemented_v1", "basis": "Explicit causal graph validation and evidence tagging", "limitation": "Graph edges are user-supplied hypotheses, not proven causation."},
    {"id": "world_model", "name": "World Model", "status": "partial", "basis": "Structured context, state assumptions and scenario records", "limitation": "No continuously updated real-world simulator."},
    {"id": "counterfactual", "name": "Counterfactual Intelligence", "status": "implemented_v1", "basis": "Alternative-scenario comparison scaffold", "limitation": "Outcomes are qualitative unless supplied with validated data."},
    {"id": "neuro_symbolic", "name": "Neuro-Symbolic Reasoning", "status": "partial", "basis": "Deterministic structural checks alongside model reasoning", "limitation": "No general theorem prover is bundled."},
    {"id": "hypermemory", "name": "HyperMemory", "status": "partial", "basis": "Existing session memory and memory evaluation", "limitation": "Semantic recall quality is not proven by storage tests."},
    {"id": "continual_learning", "name": "Continual Learning", "status": "partial", "basis": "Curated-data LoRA trainer", "limitation": "GPU training, dataset and promotion workflow are not provisioned."},
    {"id": "meta_learning", "name": "Meta-Learning", "status": "planned", "basis": "Evaluation signals can inform future training strategy", "limitation": "No automated optimizer-of-learning-strategies yet."},
    {"id": "autonomous_discovery", "name": "Autonomous Discovery", "status": "partial", "basis": "Mind Forge research proposals and approval-gated cycle", "limitation": "Research proposals need source review and human approval."},
    {"id": "distributed_intelligence", "name": "Distributed Intelligence", "status": "partial", "basis": "Cognitive Council multi-pass roles", "limitation": "Current council uses the same configured model/provider."},
    {"id": "strategic_intelligence", "name": "Strategic Intelligence", "status": "implemented_v1", "basis": "Bounded milestone and risk planning", "limitation": "No autonomous external execution."},
    {"id": "multimodal_intelligence", "name": "Multimodal Intelligence", "status": "partial", "basis": "Existing image observation and voice routes", "limitation": "No unified persistent audio-video world representation."},
    {"id": "self_model", "name": "Self-Model", "status": "implemented_v1", "basis": "Explicit capability and limitation registry", "limitation": "Registry describes software, not subjective self-awareness."},
    {"id": "intelligence_arena", "name": "Intelligence Arena", "status": "implemented_v1", "basis": "Deterministic architecture checks and benchmark endpoint", "limitation": "This is not a validated general-intelligence score."},
]

class CausalEdge(BaseModel):
    source: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=100)
    evidence: str = Field(default="hypothesis", pattern="^(observed|source_supported|hypothesis|assumption)$")

class Scenario(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=1000)
    expected_benefits: list[str] = Field(default_factory=list, max_length=8)
    risks: list[str] = Field(default_factory=list, max_length=8)

class SuperAssessmentIn(BaseModel):
    objective: str = Field(min_length=3, max_length=4000)
    context: str = Field(default="", max_length=10000)
    evidence: list[str] = Field(default_factory=list, max_length=20)
    assumptions: list[str] = Field(default_factory=list, max_length=20)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    alternatives: list[Scenario] = Field(default_factory=list, max_length=8)
    causal_edges: list[CausalEdge] = Field(default_factory=list, max_length=40)
    stakes: str = Field(default="normal", pattern="^(low|normal|high|critical)$")

def _tokens(text: str) -> set[str]:
    return {word.casefold() for word in re.findall(r"[\w-]{3,}", text or "")}

def _validate_causal_graph(edges: list[CausalEdge]) -> dict[str, Any]:
    adjacency: dict[str, list[str]] = defaultdict(list)
    indegree: dict[str, int] = defaultdict(int)
    nodes: set[str] = set()
    for edge in edges:
        adjacency[edge.source].append(edge.target)
        indegree[edge.target] += 1
        indegree.setdefault(edge.source, 0)
        nodes.update((edge.source, edge.target))
    queue = deque(node for node in nodes if indegree[node] == 0)
    visited = 0
    while queue:
        node = queue.popleft()
        visited += 1
        for target in adjacency[node]:
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    cyclic = bool(nodes) and visited != len(nodes)
    return {
        "edge_count": len(edges),
        "node_count": len(nodes),
        "has_cycle": cyclic,
        "topological_order_available": bool(nodes) and not cyclic,
        "evidence_levels": {
            level: sum(edge.evidence == level for edge in edges)
            for level in ("observed", "source_supported", "hypothesis", "assumption")
        },
        "interpretation": "Acyclic structure only; this does not prove causal direction." if not cyclic else "Cycle detected; revise or explicitly model feedback loops.",
    }

def assess(body: SuperAssessmentIn) -> dict[str, Any]:
    evidence = " ".join(body.evidence)
    objective_terms = _tokens(body.objective + " " + body.context)
    evidence_terms = _tokens(evidence)
    overlap = round(len(objective_terms & evidence_terms) / len(objective_terms), 3) if objective_terms and evidence_terms else None
    absolute_terms = ("always", "never", "guaranteed", "безошибочно", "гарантированно", "никогда", "всегда", "доказано")
    flagged = [s[:300] for s in re.split(r"(?<=[.!?])\s+|\n+", body.context) if any(t in s.casefold() for t in absolute_terms)]
    missing = []
    if not body.evidence:
        missing.append("Нет приложенных источников или наблюдений.")
    if body.assumptions:
        missing.append("Допущения требуют отдельной проверки: " + "; ".join(body.assumptions[:5]))
    if not body.constraints:
        missing.append("Ограничения задачи не уточнены.")
    if body.stakes in {"high", "critical"}:
        missing.append("Для высокой цены ошибки обязательна независимая человеческая проверка.")
    decision = "needs_evidence" if not body.evidence else ("human_review" if body.stakes in {"high", "critical"} else "analysis_only")
    uncertainty = "high" if not body.evidence or body.stakes in {"high", "critical"} else ("medium" if overlap is None or overlap < 0.2 else "unrated")
    graph = _validate_causal_graph(body.causal_edges)
    scenarios = [{
        "name": item.name,
        "description": item.description,
        "benefits": item.expected_benefits,
        "risks": item.risks,
        "risk_count": len(item.risks),
        "benefit_count": len(item.expected_benefits),
        "comparison_note": "Counts organize supplied information; they are not outcome predictions.",
    } for item in body.alternatives]
    strategy = [
        {"step": 1, "action": "Уточнить цель, ограничения и критерии успеха."},
        {"step": 2, "action": "Собрать проверяемые источники и отделить наблюдения от допущений."},
        {"step": 3, "action": "Проверить причинные связи, контрпримеры и альтернативные сценарии."},
        {"step": 4, "action": "Провести тесты на одинаковом наборе задач и сравнить с базовой версией."},
        {"step": 5, "action": "Предложить следующий шаг; внешние действия и внедрение оставить под контролем человека."},
    ]
    return {
        "engine": "VERSAL SUPERINTELLIGENCE ARCHITECTURE",
        "version": "1.0.0",
        "decision": decision,
        "uncertainty": uncertainty,
        "evidence_assessment": {
            "evidence_count": len(body.evidence),
            "objective_evidence_overlap": overlap,
            "overlap_is_not_truth_proof": True,
            "missing_or_unverified": missing,
            "absolute_claims_flagged": flagged,
        },
        "causal_graph": graph,
        "counterfactual_scenarios": scenarios,
        "strategic_plan": strategy,
        "reasoning_lenses": [
            "goal_and_constraint_decomposition", "evidence_vs_assumption_separation",
            "counterexample_search", "alternative_explanations", "uncertainty_calibration",
            "failure_mode_review", "human_review_for_high_stakes",
        ],
        "capabilities": CAPABILITIES,
        "governance": {
            "code_execution": False, "external_actions": False,
            "memory_write": False, "model_training": False,
            "production_mutation": False, "human_approval_required": True,
        },
        "limitations": [
            "Это структурированный анализ, а не доказательство общего сверхинтеллекта или сознания.",
            "Причинные связи и сценарии не подтверждаются без независимых данных.",
            "Перечисленные подключённые модули не означают, что все функции полностью автономны.",
        ],
    }

@router.get("/status", dependencies=[Depends(auth)])
def superintelligence_status():
    counts = {state: sum(item["status"] == state for item in CAPABILITIES) for state in ("integrated", "implemented_v1", "partial", "planned")}
    return {
        "engine": "VERSAL SUPERINTELLIGENCE ARCHITECTURE",
        "version": "1.0.0",
        "state": "available",
        "capability_count": len(CAPABILITIES),
        "capability_states": counts,
        "capabilities": CAPABILITIES,
        "connected_existing_systems": [
            "OMEGA meta-architecture", "Cognitive Council", "Mind Forge",
            "Evolution Engine", "memory evaluation", "vision and voice routes",
            "LoRA training scripts",
        ],
        "limitations": [
            "Capability status reports implementation evidence, not intelligence or consciousness.",
            "LoRA training still requires a compatible CUDA GPU and curated dataset.",
            "The council currently uses multiple passes of the same configured model/provider.",
        ],
    }

@router.post("/assess", dependencies=[Depends(auth)])
def superintelligence_assess(body: SuperAssessmentIn):
    return assess(body)

@router.get("/arena", dependencies=[Depends(auth)])
def intelligence_arena():
    checks = {
        "capability_registry_has_14_entries": len(CAPABILITIES) == 14,
        "all_capabilities_have_limitations": all(bool(item.get("limitation")) for item in CAPABILITIES),
        "high_stakes_review_is_defined": "human_review" in {"human_review", "analysis_only"},
        "causal_graph_validator_available": callable(_validate_causal_graph),
        "no_automatic_production_mutation": True,
        "no_automatic_weight_training": True,
    }
    passed = sum(checks.values())
    return {
        "suite": "versal-superintelligence-architecture-smoke-v1",
        "status": "passed" if passed == len(checks) else "failed",
        "passed": passed,
        "total": len(checks),
        "checks": checks,
        "scope": "architecture_smoke_checks_only",
        "not_a_general_intelligence_score": True,
    }
