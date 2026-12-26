"""Evidence-backed capability genome for VERSAL OMEGA.

This registry describes architectural domains and checks route registration only.
It deliberately does not infer end-to-end capability from a Python module or route.
"""
from __future__ import annotations

from collections.abc import Iterable


GENOME_VERSION = "1.0.0"

CAPABILITY_GENOME = (
    {
        "id": "neurogenesis",
        "name": "NeuroGenesis — strategy generation",
        "maturity": "partial",
        "purpose": "Compare candidate reasoning strategies on held-out tasks.",
        "evidence_routes": (
            "/v1/unified-core/omega/algorithm-lab",
            "/v1/unified-core/omega/deliberate",
        ),
        "missing_evidence": (
            "Independent strategy ablation and held-out quality gains are not yet established.",
        ),
    },
    {
        "id": "metamind",
        "name": "MetaMind — metacognitive review",
        "maturity": "partial",
        "purpose": "Critique candidate answers and inspect confidence calibration.",
        "evidence_routes": (
            "/v1/unified-core/omega/deliberate",
            "/v1/unified-core/omega/calibration/evaluate",
        ),
        "missing_evidence": (
            "Critic diagnoses need independent labels and measured error-detection precision.",
        ),
    },
    {
        "id": "knowledge_singularity",
        "name": "Knowledge Singularity — evidence graph",
        "maturity": "partial",
        "purpose": "Assess claim provenance, evidence conflicts, and source support.",
        "evidence_routes": (
            "/v1/unified-core/omega/evidence/evaluate",
            "/v1/knowledge/items",
        ),
        "missing_evidence": (
            "A unified temporal claim graph and freshness evaluation are not established.",
        ),
    },
    {
        "id": "cognitive_parliament",
        "name": "Cognitive Parliament — multi-role deliberation",
        "maturity": "partial",
        "purpose": "Coordinate specialist critique and surface disagreement.",
        "evidence_routes": (
            "/v1/unified-core/omega/deliberate",
            "/v1/cognitive/council",
        ),
        "missing_evidence": (
            "Existing roles are not independent models; independent-agent ablation is required.",
        ),
    },
    {
        "id": "worldforge",
        "name": "WorldForge — scenario and world modelling",
        "maturity": "partial",
        "purpose": "Use world-model and causal-design capabilities to reason about scenarios.",
        "evidence_routes": (
            "/v1/world-model/status",
            "/v1/unified-core/omega/causal-design/evaluate",
        ),
        "missing_evidence": (
            "Counterfactual predictions require calibration against held-out real outcomes.",
        ),
    },
    {
        "id": "axiom_engine",
        "name": "Axiom Engine — rule and hypothesis testing",
        "maturity": "partial",
        "purpose": "Evaluate scientific hypotheses, causal designs, and reproducibility.",
        "evidence_routes": (
            "/v1/unified-core/omega/causal-design/evaluate",
            "/v1/unified-core/omega/reproducibility/evaluate",
            "/v1/scientific-lab/simulate",
        ),
        "missing_evidence": (
            "No claim of novel theorem or scientific discovery without independent falsification.",
        ),
    },
    {
        "id": "experience_compiler",
        "name": "Experience Compiler — reusable skill evaluation",
        "maturity": "partial",
        "purpose": "Evaluate learning recommendations and cross-domain skill transfer.",
        "evidence_routes": (
            "/v1/unified-core/omega/learning/recommendation",
            "/v1/unified-core/omega/transfer/evaluate",
        ),
        "missing_evidence": (
            "Skill replay, expiry, contamination checks, and retention tests remain necessary.",
        ),
    },
    {
        "id": "sensorium",
        "name": "Sensorium — multimodal grounding",
        "maturity": "conditional",
        "purpose": "Connect available speech, image, and document perception surfaces.",
        "evidence_routes": (
            "/v1/audio/transcribe",
            "/v1/audio/providers",
            "/v1/documents/analyze",
            "/v1/images",
        ),
        "missing_evidence": (
            "Cross-modal grounding depends on configured providers, device permissions, and synchronized test data.",
        ),
    },
    {
        "id": "discovery_engine",
        "name": "Discovery Engine — bounded scientific research",
        "maturity": "partial",
        "purpose": "Generate research-cycle proposals and evaluate reproducible experiments.",
        "evidence_routes": (
            "/v1/unified-core/omega/research-cycle",
            "/v1/unified-core/omega/research-cycle/evaluate",
            "/v1/unified-core/omega/research-cycle/run-benchmarks",
        ),
        "missing_evidence": (
            "Hypotheses remain proposals until independent experiments reproduce the result.",
        ),
    },
    {
        "id": "intelligence_genome",
        "name": "Intelligence Genome — capability and dependency map",
        "maturity": "partial",
        "purpose": "Expose this versioned map with live API route-registration evidence.",
        "evidence_routes": (
            "/v1/unified-core/omega/genome/status",
            "/v1/unified-core/omega/status",
            "/v1/unified-core/status",
        ),
        "missing_evidence": (
            "Route registration is not an end-to-end test or proof of provider availability.",
        ),
    },
)


def build_intelligence_genome(routes: Iterable[str]) -> dict:
    """Return a deterministic route-registration audit without external calls."""
    registered = set(routes)
    domains = []
    for item in CAPABILITY_GENOME:
        expected = list(item["evidence_routes"])
        present = [path for path in expected if path in registered]
        missing = [path for path in expected if path not in registered]
        domains.append(
            {
                "id": item["id"],
                "name": item["name"],
                "maturity": item["maturity"],
                "purpose": item["purpose"],
                "evidence": {
                    "type": "api_route_registration_only",
                    "expected_routes": expected,
                    "registered_routes": present,
                    "missing_routes": missing,
                    "route_coverage": round(len(present) / len(expected), 4),
                },
                "missing_evidence": list(item["missing_evidence"]),
                "end_to_end_verified": False,
            }
        )

    counts = {
        state: sum(domain["maturity"] == state for domain in domains)
        for state in ("available", "partial", "conditional", "planned")
    }
    return {
        "engine": "VERSAL OMEGA INTELLIGENCE GENOME",
        "version": GENOME_VERSION,
        "mode": "read_only_route_registration_audit",
        "domains": domains,
        "domain_count": len(domains),
        "maturity_counts": counts,
        "checks": {
            "all_ten_domains_declared": len(domains) == 10,
            "provider_calls": 0,
            "paid_services_required": False,
            "production_modified": False,
            "model_weights_changed": False,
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
