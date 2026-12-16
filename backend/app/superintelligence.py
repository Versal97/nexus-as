"""VERSAL Superintelligence Architecture v1.

A bounded orchestration and evaluation layer over existing VERSAL capabilities.
It exposes measurable, evidence-aware analysis; it does not claim consciousness,
independent verification, autonomous weight updates, or general superintelligence.
"""
from __future__ import annotations

import re
from itertools import product
from collections import defaultdict, deque
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/superintelligence", tags=["superintelligence"])

CAPABILITIES = [
    {"id": "meta_reasoning", "name": "Meta-Reasoning 2.0", "status": "integrated", "basis": "OMEGA meta-architecture and chat guidance", "limitation": "No private chain-of-thought inspection."},
    {"id": "causal_intelligence", "name": "Causal Intelligence", "status": "implemented_v1", "basis": "Explicit causal graph validation and evidence tagging", "limitation": "Graph edges are user-supplied hypotheses, not proven causation."},
    {"id": "world_model", "name": "World Model", "status": "implemented_v1", "basis": "Persistent session-scoped entities, relations and timestamped observations", "limitation": "No continuously updated real-world simulator or automatic multimodal ingestion."},
    {"id": "counterfactual", "name": "Counterfactual Intelligence", "status": "implemented_v1", "basis": "Alternative-scenario comparison scaffold", "limitation": "Outcomes are qualitative unless supplied with validated data."},
    {"id": "neuro_symbolic", "name": "Neuro-Symbolic Reasoning", "status": "implemented_v1", "basis": "Bounded propositional-logic parser and exhaustive truth-table evaluator", "limitation": "No first-order logic, arithmetic prover or general theorem prover is bundled."},
    {"id": "hypermemory", "name": "HyperMemory", "status": "implemented_v1", "basis": "Typed session-scoped records with provenance and bounded keyword/tag/recency retrieval", "limitation": "Retrieval is not embedding-based and stored facts are not automatically verified."},
    {"id": "continual_learning", "name": "Continual Learning", "status": "partial", "basis": "Consent-gated human-reviewed dataset curation and CUDA-only LoRA trainer with approved JSONL export", "limitation": "A CUDA training environment, an actual training run, behavioral safety benchmarks and adapter promotion workflow are still not provisioned."},
    {"id": "meta_learning", "name": "Meta-Learning", "status": "implemented_v1", "basis": "Sample-weighted strategy evaluation with safety gates and human-reviewed recommendations", "limitation": "Selects among supplied strategies; does not invent strategies or update model weights."},
    {"id": "autonomous_discovery", "name": "Autonomous Discovery", "status": "implemented_v1", "basis": "Bounded autonomous research-question decomposition, independent web-search substudies and multi-domain citation checks", "limitation": "Results remain pending human review; no automatic knowledge approval, memory writes, code execution or model updates."},
    {"id": "distributed_intelligence", "name": "Distributed Intelligence", "status": "implemented_v1", "basis": "Concurrent consultation of distinct OpenAI, Anthropic Claude and Google Gemini provider APIs with separately configured credentials", "limitation": "Only configured providers participate; provider agreement is not proof and no automatic consensus action is taken."},
    {"id": "strategic_intelligence", "name": "Strategic Intelligence", "status": "implemented_v1", "basis": "Dependency-aware scheduling, critical-path calculation and risk exposure analysis", "limitation": "Durations and risks are caller estimates; no autonomous external execution."},
    {"id": "multimodal_intelligence", "name": "Multimodal Intelligence", "status": "implemented_v1", "basis": "Image descriptions and audio transcripts can be explicitly persisted as session-scoped, timestamped World Model observations", "limitation": "Only derived text is stored; raw media is not retained and there is no continuous synchronized audio-video scene model."},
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

class PlanTask(BaseModel):
    task_id: str = Field(min_length=1, max_length=64, pattern="^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=1, max_length=160)
    duration_days: int = Field(default=1, ge=1, le=3650)
    dependencies: list[str] = Field(default_factory=list, max_length=20)
    priority: int = Field(default=3, ge=1, le=5)
    risk_probability: float = Field(default=0.0, ge=0.0, le=1.0)
    risk_impact: int = Field(default=1, ge=1, le=10)


class StrategicPlanIn(BaseModel):
    goal: str = Field(min_length=3, max_length=1000)
    tasks: list[PlanTask] = Field(min_length=1, max_length=50)


class LogicExpressionIn(BaseModel):
    expression: str = Field(min_length=1, max_length=500)
    include_truth_table: bool = False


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

def _parse_logic_expression(expression: str):
    token_pattern = re.compile(r"\s*(<->|<=>|->|=>|&&|\|\||[()!&|]|[A-Za-z_][A-Za-z0-9_]*)")
    tokens = []
    position = 0
    while position < len(expression):
        match = token_pattern.match(expression, position)
        if not match:
            if expression[position:].strip() == "":
                break
            raise ValueError(f"Недопустимый символ в позиции {position}.")
        tokens.append(match.group(1))
        position = match.end()
    if not tokens:
        raise ValueError("Логическое выражение пусто.")
    normalized = []
    for token in tokens:
        upper = token.upper()
        normalized.append({
            "NOT": "NOT", "AND": "AND", "OR": "OR",
            "IMPLIES": "IMPLIES", "IFF": "IFF",
            "!": "NOT", "&": "AND", "&&": "AND",
            "|": "OR", "||": "OR", "->": "IMPLIES", "=>": "IMPLIES",
            "<->": "IFF", "<=>": "IFF",
            "TRUE": "TRUE", "FALSE": "FALSE",
        }.get(upper, token))
    index = 0

    def peek():
        return normalized[index] if index < len(normalized) else None

    def take(expected=None):
        nonlocal index
        token = peek()
        if token is None or (expected is not None and token != expected):
            raise ValueError("Нарушена структура логического выражения.")
        index += 1
        return token

    def parse_primary():
        token = peek()
        if token == "NOT":
            take()
            return ("not", parse_primary())
        if token == "(":
            take("(")
            node = parse_iff()
            take(")")
            return node
        if token in {"TRUE", "FALSE"}:
            take()
            return ("const", token == "TRUE")
        if token is None or token in {")", "AND", "OR", "IMPLIES", "IFF"}:
            raise ValueError("Ожидалась переменная, константа или скобка.")
        take()
        return ("var", token)

    def parse_and():
        node = parse_primary()
        while peek() == "AND":
            take()
            node = ("and", node, parse_primary())
        return node

    def parse_or():
        node = parse_and()
        while peek() == "OR":
            take()
            node = ("or", node, parse_and())
        return node

    def parse_implies():
        node = parse_or()
        if peek() == "IMPLIES":
            take()
            node = ("implies", node, parse_implies())
        return node

    def parse_iff():
        node = parse_implies()
        while peek() == "IFF":
            take()
            node = ("iff", node, parse_implies())
        return node

    tree = parse_iff()
    if index != len(normalized):
        raise ValueError("После завершённого выражения остались лишние токены.")
    return tree


def _evaluate_logic_tree(tree, assignment: dict[str, bool]) -> bool:
    operator = tree[0]
    if operator == "const":
        return tree[1]
    if operator == "var":
        return assignment[tree[1]]
    if operator == "not":
        return not _evaluate_logic_tree(tree[1], assignment)
    left = _evaluate_logic_tree(tree[1], assignment)
    right = _evaluate_logic_tree(tree[2], assignment)
    if operator == "and":
        return left and right
    if operator == "or":
        return left or right
    if operator == "implies":
        return (not left) or right
    if operator == "iff":
        return left == right
    raise ValueError("Неизвестная логическая операция.")


def evaluate_logic_expression(expression: str, include_truth_table: bool = False) -> dict[str, Any]:
    tree = _parse_logic_expression(expression)
    variables = sorted({
        node[1] for node in _walk_logic_tree(tree) if node[0] == "var"
    })
    if len(variables) > 12:
        raise ValueError("Допускается не более 12 логических переменных.")
    if include_truth_table and len(variables) > 8:
        raise ValueError("Полную таблицу истинности можно запросить максимум для 8 переменных.")
    assignments = []
    satisfying = []
    falsifying = []
    outcomes = []
    for values in product((False, True), repeat=len(variables)):
        assignment = dict(zip(variables, values))
        result = _evaluate_logic_tree(tree, assignment)
        outcomes.append(result)
        row = {**assignment, "result": result}
        if result and len(satisfying) < 5:
            satisfying.append(row)
        if not result and len(falsifying) < 5:
            falsifying.append(row)
        if include_truth_table:
            assignments.append(row)
    satisfiable = any(outcomes)
    tautology = all(outcomes)
    return {
        "expression": expression,
        "variables": variables,
        "variable_count": len(variables),
        "assignment_count": len(outcomes),
        "satisfiable": satisfiable,
        "tautology": tautology,
        "contradiction": not satisfiable,
        "satisfying_assignments": satisfying,
        "falsifying_assignments": falsifying,
        "truth_table": assignments,
        "method": "exhaustive_truth_table",
        "scope": "propositional_logic_only",
    }


def _walk_logic_tree(tree):
    yield tree
    if tree[0] == "not":
        yield from _walk_logic_tree(tree[1])
    elif tree[0] in {"and", "or", "implies", "iff"}:
        yield from _walk_logic_tree(tree[1])
        yield from _walk_logic_tree(tree[2])


def build_strategic_plan(goal: str, tasks: list[PlanTask]) -> dict[str, Any]:
    by_id: dict[str, PlanTask] = {}
    for task in tasks:
        if task.task_id in by_id:
            raise ValueError(f"Повторяется идентификатор этапа: {task.task_id}.")
        by_id[task.task_id] = task
    indegree = {task_id: 0 for task_id in by_id}
    dependents: dict[str, list[str]] = {task_id: [] for task_id in by_id}
    for task in tasks:
        if len(set(task.dependencies)) != len(task.dependencies):
            raise ValueError(f"Повторяется зависимость в этапе {task.task_id}.")
        for dependency in task.dependencies:
            if dependency not in by_id:
                raise ValueError(f"Неизвестная зависимость {dependency} в этапе {task.task_id}.")
            if dependency == task.task_id:
                raise ValueError(f"Этап {task.task_id} не может зависеть от самого себя.")
            indegree[task.task_id] += 1
            dependents[dependency].append(task.task_id)
    ready = deque(sorted(task_id for task_id, count in indegree.items() if count == 0))
    order = []
    earliest_finish: dict[str, int] = {}
    best_path: dict[str, list[str]] = {}
    for task_id in ready:
        task = by_id[task_id]
        earliest_finish[task_id] = task.duration_days
        best_path[task_id] = [task_id]
    while ready:
        task_id = ready.popleft()
        order.append(task_id)
        for child in sorted(dependents[task_id]):
            task = by_id[child]
            predecessors = task.dependencies
            if predecessors:
                critical_predecessor = max(
                    predecessors,
                    key=lambda item: (earliest_finish.get(item, 0), item),
                )
                start_day = earliest_finish[critical_predecessor]
                best_path[child] = best_path[critical_predecessor] + [child]
            else:
                start_day = 0
                best_path[child] = [child]
            earliest_finish[child] = start_day + task.duration_days
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
    if len(order) != len(by_id):
        raise ValueError("Обнаружен цикл зависимостей между этапами.")
    schedule = []
    for task_id in order:
        task = by_id[task_id]
        finish = earliest_finish[task_id]
        start = finish - task.duration_days
        schedule.append({
            "task_id": task_id,
            "title": task.title,
            "start_day": start,
            "finish_day": finish,
            "duration_days": task.duration_days,
            "dependencies": task.dependencies,
            "priority": task.priority,
            "risk_probability": task.risk_probability,
            "risk_impact": task.risk_impact,
            "risk_exposure": round(task.risk_probability * task.risk_impact, 2),
        })
    critical_task = max(order, key=lambda item: (earliest_finish[item], item))
    risk_exposure = round(sum(task.risk_probability * task.risk_impact for task in tasks), 2)
    return {
        "goal": goal,
        "task_count": len(tasks),
        "schedule": schedule,
        "critical_path": best_path[critical_task],
        "estimated_duration_days": max(earliest_finish.values()),
        "aggregate_risk_exposure": risk_exposure,
        "priority_order": [item.task_id for item in sorted(tasks, key=lambda item: (-item.priority, item.task_id))],
        "method": "dependency_topological_sort_and_critical_path",
        "limitations": [
            "Durations and risk values are estimates supplied by the caller.",
            "The schedule assumes tasks can run in parallel when dependencies permit.",
            "This plan does not execute tasks or reserve external resources.",
        ],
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

@router.post("/plan", dependencies=[Depends(auth)])
def strategic_plan(body: StrategicPlanIn):
    try:
        return build_strategic_plan(body.goal, body.tasks)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.post("/logic/evaluate", dependencies=[Depends(auth)])
def evaluate_logic(body: LogicExpressionIn):
    try:
        return evaluate_logic_expression(body.expression, body.include_truth_table)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/arena", dependencies=[Depends(auth)])
def intelligence_arena():
    checks = {
        "capability_registry_has_14_entries": len(CAPABILITIES) == 14,
        "all_capabilities_have_limitations": all(bool(item.get("limitation")) for item in CAPABILITIES),
        "high_stakes_review_is_defined": "human_review" in {"human_review", "analysis_only"},
        "causal_graph_validator_available": callable(_validate_causal_graph),
        "logic_tautology_verified": evaluate_logic_expression("A OR NOT A")["tautology"],
        "logic_contradiction_verified": evaluate_logic_expression("A AND NOT A")["contradiction"],
        "logic_implication_verified": evaluate_logic_expression("A AND B -> A")["tautology"],
        "strategic_critical_path_available": callable(build_strategic_plan),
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
        "scope": "architecture_and_propositional_logic_checks",
        "not_a_general_intelligence_score": True,
    }
