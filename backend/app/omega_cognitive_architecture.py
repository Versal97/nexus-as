"""VERSAL OMEGA ∞: evidence-aware unified cognitive architecture.

This module composes existing registered capabilities into a transparent,
route-aware plan. It does not call models, execute tools, train weights, or
claim that research-stage capabilities are fully operational.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

ARCHITECTURE_VERSION = "1.0.0"

# The ten research directions are mapped to concrete repository capabilities.
# Route presence means registration only; it is not an end-to-end availability claim.
LAYERS = [
    {
        "id": "meta_intelligence",
        "ai6_faculties": ["metacognition"],
        "name": "Meta-Intelligence Core",
        "purpose": "Select and critique reasoning strategies for the task.",
        "routes": ["/v1/meta-intelligence/status", "/v1/meta-intelligence/deliberate"],
        "evidence": ["meta_intelligence", "omega_deliberate"],
        "limitations": ["Strategy selection is bounded by the implemented task taxonomy and available tools."],
    },
    {
        "id": "world_model",
        "ai6_faculties": ["strategic"],
        "name": "World Model Engine",
        "purpose": "Use registered world-model observations and causal-design checks to reason about state and change.",
        "routes": [
            "/v1/world-model/status",
            "/v1/world-model/causal-hypotheses/{relation_id}/evaluations",
            "/v1/world-model/scenarios/project",
            "/v1/unified-core/omega/cognitive-architecture/session-simulate",
        ],
        "evidence": ["world_model", "omega_causal_design", "deterministic_scenario_projection"],
        "limitations": [
            "Scenario projection applies only caller-supplied deterministic rules; it does not infer causality or provide a verified digital twin."
        ],
    },
    {
        "id": "abstract_reasoning",
        "ai6_faculties": ["neural_reasoning"],
        "name": "Abstract Reasoning Engine",
        "purpose": "Route formal, mathematical, and cross-domain reasoning to their specialist capabilities.",
        "routes": ["/v1/reasoning/status", "/v1/reasoning/logic/status"],
        "evidence": ["reasoning", "formal_logic", "omega_transfer_matrix"],
        "limitations": ["Correctness remains domain-specific and requires independent tests."],
    },
    {
        "id": "recursive_improvement",
        "ai6_faculties": ["evolution"],
        "name": "Recursive Intelligence Engine",
        "purpose": "Turn measured failures into isolated, testable improvement proposals.",
        "routes": ["/v1/learning/reflect", "/v1/evolution/engine/status", "/v1/meta-learning/status"],
        "evidence": ["self_learning", "evolution", "omega_experiment_gate"],
        "limitations": ["No automatic source-code mutation, weight updates, or production promotion."],
    },
    {
        "id": "knowledge_synthesis",
        "ai6_faculties": ["memory"],
        "name": "Universal Knowledge Synthesis",
        "purpose": "Connect research, knowledge records, provenance, and conflicting evidence.",
        "routes": ["/v1/knowledge/research", "/v1/knowledge/audits"],
        "evidence": ["knowledge_research", "knowledge_auditor", "omega_evidence"],
        "limitations": ["Source truth and freshness must be checked; metadata alone does not verify a claim."],
    },
    {
        "id": "discovery",
        "ai6_faculties": ["science", "creativity"],
        "name": "Discovery Intelligence",
        "purpose": "Frame hypotheses and reproducible research cycles.",
        "routes": ["/v1/scientific-lab/status", "/v1/mind-forge/research-cycle"],
        "evidence": ["scientific_lab", "omega_research_cycle", "omega_algorithm_lab"],
        "limitations": ["A research plan is not a scientific discovery until independently reproduced."],
    },
    {
        "id": "parallel_reasoning",
        "ai6_faculties": ["collective"],
        "name": "Parallel Thought Universe",
        "purpose": "Coordinate specialist perspectives and compare independent candidate approaches.",
        "routes": ["/v1/cognitive/council/status", "/v1/agent/plan"],
        "evidence": ["cognitive_council", "agent_orchestrator"],
        "limitations": ["Parallel execution depends on configured capabilities and is not guaranteed by this planner."],
    },
    {
        "id": "epistemic_intelligence",
        "ai6_faculties": ["metacognition"],
        "name": "Truth and Uncertainty Engine",
        "purpose": "Track evidence quality, calibration, reproducibility, and unresolved uncertainty.",
        "routes": ["/v1/meta-intelligence/review", "/v1/knowledge/audits", "/v1/self-awareness/status"],
        "evidence": ["omega_evidence", "omega_calibration", "omega_reproducibility"],
        "limitations": ["Scores summarize supplied evidence and do not establish objective truth."],
    },
    {
        "id": "architecture_evolution",
        "ai6_faculties": ["evolution", "autonomy"],
        "name": "Cognitive Architecture Evolution",
        "purpose": "Compare candidate strategies and architecture changes under regression and approval gates.",
        "routes": ["/v1/evolution/status", "/v1/meta-architecture/assess", "/v1/horizons/workflows"],
        "evidence": ["evolution_lab", "omega_experiment_gate", "candidate_lab"],
        "limitations": ["Candidate results require independent review; deployment remains a separate human decision."],
    },
    {
        "id": "multimodal_unification",
        "ai6_faculties": ["universal"],
        "name": "Unified Multimodal Mind",
        "purpose": "Coordinate text, image, audio, and other modalities where routes and providers are available.",
        "routes": ["/v1/multimodal/status", "/v1/vision/observe", "/v1/chat"],
        "evidence": ["conversation", "speech", "vision", "multimodal_bridge"],
        "limitations": ["Actual modality support depends on provider configuration, device permissions, and input availability."],
    },
]


COORDINATOR_ROUTES = [
    "/v1/unified-core/omega/cognitive-architecture/assess",
    "/v1/unified-core/omega/cognitive-architecture/session-assess",
    "/v1/unified-core/omega/cognitive-architecture/session-simulate",
]


class CognitiveArchitecturePlanIn(BaseModel):
    objective: str = Field(min_length=8, max_length=4000)
    domain: Literal["general", "research", "engineering", "science", "planning", "decision"] = "general"
    risk_level: Literal["low", "normal", "high", "critical"] = "normal"
    constraints: list[str] = Field(default_factory=list, max_length=20)
    available_inputs: list[Literal["text", "files", "image", "audio", "video", "web"]] = Field(
        default_factory=lambda: ["text"], max_length=6
    )
    max_hypotheses: int = Field(default=3, ge=1, le=10)

    @field_validator("objective")
    @classmethod
    def clean_objective(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Objective cannot be blank.")
        return value

    @field_validator("constraints")
    @classmethod
    def clean_constraints(cls, values: list[str]) -> list[str]:
        cleaned = [item.strip() for item in values]
        if any(not item for item in cleaned):
            raise ValueError("constraints_must_not_be_blank")
        if any(len(item) > 300 for item in cleaned):
            raise ValueError("constraint_items_must_be_at_most_300_chars")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("constraints_must_be_unique")
        return cleaned

    @field_validator("available_inputs")
    @classmethod
    def unique_available_inputs(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values):
            raise ValueError("available_inputs_must_be_unique")
        return values


def build_cognitive_architecture_status(routes, ai6_registry: dict | None = None) -> dict:
    route_set = set(routes)
    ai6_faculties = {
        item["id"]: item
        for item in (ai6_registry or {}).get("faculties", [])
        if isinstance(item, dict) and item.get("id")
    }
    systems = []
    for layer in LAYERS:
        registered = [path for path in layer["routes"] if path in route_set]
        missing = [path for path in layer["routes"] if path not in route_set]
        if not missing:
            status = "registered"
        elif registered:
            status = "partial"
        else:
            status = "not_registered"
        linked_faculties = [
            ai6_faculties[key]
            for key in layer.get("ai6_faculties", [])
            if key in ai6_faculties
        ]
        adapter_ids = sorted({
            adapter_id
            for faculty in linked_faculties
            for adapter_id in faculty.get("integration_gate", {}).get("adapter_ids", [])
        })
        systems.append({
            **layer,
            "status": status,
            "registered_routes": registered,
            "missing_routes": missing,
            "ai6_integration": {
                "linked_faculties": [item.get("id") for item in linked_faculties],
                "faculty_count": len(linked_faculties),
                "adapter_ids": adapter_ids,
                "adapter_registered": bool(linked_faculties) and all(
                    item.get("integration_gate", {}).get("adapter_registered", False)
                    for item in linked_faculties
                ),
                "implementation_available": bool(linked_faculties) and all(
                    item.get("integration_gate", {}).get("implementation_available", False)
                    for item in linked_faculties
                ),
                "contract_tests_declared": bool(linked_faculties) and all(
                    item.get("integration_gate", {}).get("contract_tests_declared", False)
                    for item in linked_faculties
                ),
                "runtime_invocation_verified": False,
                "runtime_invocation_status": "not_observed",
                "maturity": [item.get("maturity", "unknown") for item in linked_faculties],
            },
        })
    counts = {key: sum(item["status"] == key for item in systems)
              for key in ("registered", "partial", "not_registered")}
    return {
        "engine": "VERSAL OMEGA UNIFIED COGNITIVE ARCHITECTURE",
        "version": ARCHITECTURE_VERSION,
        "status": "registered_with_gaps" if counts["partial"] or counts["not_registered"] else "all_routes_registered",
        "layers": systems,
        "coordinator_routes": {
            "registered": [path for path in COORDINATOR_ROUTES if path in route_set],
            "missing": [path for path in COORDINATOR_ROUTES if path not in route_set],
        },
        "counts": counts,
        "ai6_coverage": (ai6_registry or {}).get("canonical_adapter_coverage", {
            "faculties_with_registered_adapters": 0,
            "faculties_total": 0,
            "adapter_count": 0,
            "all_faculties_covered": False,
        }),
        "execution": {
            "provider_calls": 0,
            "external_network_calls": 0,
            "tasks_executed": False,
            "model_weights_changed": False,
            "persistent_data_written": False,
            "production_changed": False,
        },
        "governance": {
            "human_approval_required_for_code_or_model_changes": True,
            "automatic_deployment": False,
            "automatic_promotion": False,
        },
        "limitations": [
            "Registered API routes do not prove that providers, credentials, quotas, or end-to-end workflows are operational.",
            "Several layers are orchestration and evaluation interfaces, not autonomous general-purpose cognitive engines.",
            "This architecture does not establish AGI, consciousness, or superhuman intelligence.",
        ],
    }


def build_cognitive_architecture_plan(body: CognitiveArchitecturePlanIn, routes) -> dict:
    route_set = set(routes)
    high_stakes = body.risk_level in {"high", "critical"}
    # Preserve the complete ten-layer architecture for every domain.
    # Inputs and domain shape the request context, not the existence of layers.
    relevant = list(LAYERS)

    stages = []
    for index, layer in enumerate(relevant, start=1):
        registered = [path for path in layer["routes"] if path in route_set]
        missing = [path for path in layer["routes"] if path not in route_set]
        stages.append({
            "order": index,
            "layer_id": layer["id"],
            "stage": layer["name"],
            "objective": layer["purpose"],
            "status": "route_registered" if registered else "capability_unavailable_or_unregistered",
            "registered_routes": registered,
            "missing_routes": missing,
            "requires_external_execution": False,
        })

    return {
        "engine": "VERSAL OMEGA UNIFIED COGNITIVE PLANNER",
        "version": ARCHITECTURE_VERSION,
        "plan_only": True,
        "execution_started": False,
        "objective": body.objective,
        "coordinator_routes": {
            "registered": [path for path in COORDINATOR_ROUTES if path in route_set],
            "missing": [path for path in COORDINATOR_ROUTES if path not in route_set],
        },
        "domain": body.domain,
        "risk_level": body.risk_level,
        "constraints": body.constraints,
        "available_inputs": body.available_inputs,
        "hypothesis_budget": body.max_hypotheses,
        "parallel_workstreams": [
            {"id": "A", "focus": "Primary solution and evidence gathering"},
            {"id": "B", "focus": "Independent alternative architecture"},
            {"id": "C", "focus": "Counterexamples and adversarial review"},
            {"id": "D", "focus": "Causal model and dependency analysis"},
            {"id": "E", "focus": "Quantitative and formal reasoning"},
            {"id": "F", "focus": "Source provenance and factual verification"},
            {"id": "G", "focus": "Risk, uncertainty, and failure modes"},
            {"id": "H", "focus": "Cross-domain transfer and analogies"},
            {"id": "I", "focus": "Implementation feasibility and constraints"},
            {"id": "J", "focus": "Independent synthesis and regression criteria"},
        ],
        "stages": stages,
        "verification_gates": [
            {"gate": "evidence_provenance", "required": True},
            {"gate": "independent_countercheck", "required": True},
            {"gate": "uncertainty_and_limitations", "required": True},
            {"gate": "regression_and_safety_tests", "required": True},
            {"gate": "human_approval_before_change", "required": True},
        ],
        "stop_conditions": [
            "Required capability or evidence is unavailable.",
            "Independent checks reveal an unresolved contradiction.",
            "Safety, privacy, or regression checks fail.",
            "The result does not improve the predefined baseline.",
            "Human approval for a consequential change is absent.",
        ],
        "governance": {
            "provider_calls": 0,
            "external_network_calls": 0,
            "tool_execution": False,
            "code_execution": False,
            "model_training": False,
            "production_changes": False,
            "deployment": False,
            "human_review_required_before_changes": True,
            "high_stakes_review_required": high_stakes,
        },
        "limitations": [
            "This endpoint creates a route-aware plan; it does not execute the listed stages or call the underlying modules.",
            "Parallel workstreams are a planning structure, not proof that three agents ran concurrently.",
            "World simulation, novel discovery, and general intelligence require separate operational implementations and empirical validation.",
        ],
    }
