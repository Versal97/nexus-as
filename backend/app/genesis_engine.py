"""VERSAL GENESIS: auditable planner for controlled intelligence evolution.

This module designs experiments and workstreams. It does not train models, execute
code, call providers, change production, or approve its own proposals.
"""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/genesis", tags=["VERSAL Genesis"])


class GenesisPlanIn(BaseModel):
    task: str = Field(min_length=3, max_length=12000)
    objectives: list[str] = Field(default_factory=list, max_length=12)
    constraints: list[str] = Field(default_factory=list, max_length=12)
    risk_level: Literal["low", "normal", "high", "critical"] = "normal"


WORKSTREAMS = {
    "reasoning": {
        "label": "Reasoning and verification",
        "signals": ("reason", "рассуж", "логик", "гипотез", "вывод", "analysis", "анализ"),
        "deliverables": ["Define representative reasoning tasks", "Add counterexample and uncertainty checks", "Measure accuracy and calibration"],
    },
    "knowledge": {
        "label": "Knowledge and research",
        "signals": ("research", "исслед", "knowledge", "знани", "источник", "наук", "evidence", "доказ"),
        "deliverables": ["Track source provenance and timestamps", "Separate evidence, inference, and hypothesis", "Add freshness and contradiction checks"],
    },
    "memory": {
        "label": "Long-term context and memory",
        "signals": ("memory", "памят", "context", "контекст", "history", "истори"),
        "deliverables": ["Define memory lifecycle and retention rules", "Measure retrieval relevance", "Test isolation and deletion behavior"],
    },
    "agents": {
        "label": "Multi-agent coordination",
        "signals": ("agent", "агент", "multi-agent", "коллектив", "команд"),
        "deliverables": ["Define narrow agent contracts", "Add bounded task routing and budgets", "Require independent synthesis and conflict reporting"],
    },
    "evolution": {
        "label": "Controlled self-evolution",
        "signals": ("evolution", "эволюц", "самоулучш", "саморазв", "improv", "улучш"),
        "deliverables": ["Generate a versioned improvement hypothesis", "Run isolated tests against a fixed baseline", "Require human approval before adoption"],
    },
    "simulation": {
        "label": "Simulation and scenario testing",
        "signals": ("simulat", "симуляц", "scenario", "сценар", "forecast", "прогноз"),
        "deliverables": ["Specify assumptions and model boundaries", "Compare alternative scenarios", "Validate predictions against held-out outcomes"],
    },
    "engineering": {
        "label": "Autonomous engineering",
        "signals": ("code", "код", "software", "разработ", "build", "созда", "deploy", "деплой"),
        "deliverables": ["Produce a minimal patch proposal", "Run static checks and focused tests", "Open a reviewable change without merging or deploying"],
    },
    "governance": {
        "label": "Safety and governance",
        "signals": ("safety", "безопас", "permission", "разреш", "govern", "control", "контрол"),
        "deliverables": ["Map permissions and threat boundaries", "Add audit events and rollback criteria", "Keep high-impact actions behind human approval"],
    },
    "meta_learning": {
        "label": "Meta-learning and learning strategy",
        "signals": ("meta-learning", "meta learning", "метаобуч", "способ обуч", "learning strategy"),
        "deliverables": ["Compare learning strategies on fixed tasks", "Track learning efficiency and regressions", "Retain only strategies supported by repeatable evidence"],
    },
    "scientific_discovery": {
        "label": "Autonomous scientific discovery",
        "signals": ("scientific", "научн", "discovery", "открыти", "эксперимент", "hypothesis", "гипотез"),
        "deliverables": ["Register falsifiable hypotheses and expected observations", "Record methods, evidence, and negative results", "Require independent reproduction before calling a discovery verified"],
    },
    "model_factory": {
        "label": "Specialized model research",
        "signals": ("model factory", "модельн", "обучен модел", "fine-tun", "fine tun", "weights", "вес модели"),
        "deliverables": ["Assess data rights, quality, and compute requirements", "Prepare isolated training/evaluation proposals", "Compare candidate models against fixed baselines before any adoption"],
    },
    "genome": {
        "label": "Intelligence genome and evolution history",
        "signals": ("genome", "геном", "evolution history", "история эволюц", "capability history"),
        "deliverables": ["Store versioned hypotheses, skills, failures, and discoveries", "Attach provenance and confidence to every recorded claim", "Deduplicate repeated events and preserve session isolation"],
    },
    "benchmark": {
        "label": "Intelligence benchmark laboratory",
        "signals": ("benchmark", "бенчмарк", "метрик", "оценк качеств", "benchmarking"),
        "deliverables": ["Define fixed suites and versioned baselines", "Record candidate metrics and guardrail regressions", "Separate measured results from unverified claims"],
    },
}

BASE_GATES = [
    {"id": "G1", "name": "Problem definition", "pass_criteria": "A measurable objective, scope, baseline, and constraints are recorded."},
    {"id": "G2", "name": "Evidence and design review", "pass_criteria": "Assumptions, sources, risks, and alternatives are documented."},
    {"id": "G3", "name": "Isolated experiment", "pass_criteria": "The candidate is tested away from production against a fixed baseline."},
    {"id": "G4", "name": "Independent verification", "pass_criteria": "Tests, regression checks, and resource limits pass; limitations are reported."},
    {"id": "G5", "name": "Human adoption decision", "pass_criteria": "A human explicitly approves or rejects the versioned proposal."},
]


def _match_workstreams(task: str, objectives: list[str]) -> list[str]:
    text = " ".join([task, *objectives]).casefold()
    selected = []
    for key, spec in WORKSTREAMS.items():
        if any(signal in text for signal in spec["signals"]):
            selected.append(key)
    # A general request still receives a useful core path, not an empty plan.
    if not selected:
        selected = ["reasoning", "knowledge", "governance"]
    if "governance" not in selected:
        selected.append("governance")
    return selected


def build_genesis_plan(body: GenesisPlanIn) -> dict:
    selected = _match_workstreams(body.task, body.objectives)
    workstreams = [
        {
            "id": key,
            "name": WORKSTREAMS[key]["label"],
            "deliverables": list(WORKSTREAMS[key]["deliverables"]),
        }
        for key in selected
    ]
    gates = [dict(gate) for gate in BASE_GATES]
    if body.risk_level in {"high", "critical"}:
        gates.insert(3, {
            "id": "G3A",
            "name": "Enhanced risk review",
            "pass_criteria": "Abuse cases, rollback plan, data exposure, and worst-case impact are independently reviewed.",
        })
    return {
        "engine": "VERSAL GENESIS CORE",
        "version": "0.2.0",
        "mode": "deterministic_architecture_planning",
        "task": body.task.strip(),
        "objectives": [item.strip() for item in body.objectives if item.strip()],
        "constraints": [item.strip() for item in body.constraints if item.strip()],
        "risk_level": body.risk_level,
        "workstreams": workstreams,
        "gates": gates,
        "execution_policy": {
            "provider_calls": 0,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
            "automatic_merge_or_deploy": False,
            "human_approval_required": True,
        },
        "limitations": [
            "Workstream selection uses transparent keyword signals; it is not semantic model reasoning.",
            "The planner creates a proposal only; it does not execute experiments or train model weights.",
            "Passing this plan is not evidence that a proposed capability works.",
        ],
        "next_step": "Convert the selected workstreams into small, independently testable pull requests.",
    }


@router.get("/status", dependencies=[Depends(auth)])
def genesis_status():
    return {
        "engine": "VERSAL GENESIS CORE",
        "version": "0.1.0",
        "status": "available",
        "capabilities": ["workstream_planning", "verification_gates", "risk_escalation", "human_approval_policy", "meta_learning_planning", "scientific_discovery_planning", "model_research_planning", "genome_planning", "benchmark_planning"],
        "execution": {"provider_calls": 0, "code_execution": False, "production_changes": False},
    }


@router.post("/plan", dependencies=[Depends(auth)])
def genesis_plan(body: GenesisPlanIn):
    return build_genesis_plan(body)
