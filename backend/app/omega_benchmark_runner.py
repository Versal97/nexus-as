"""Allowlisted, deterministic local contract benchmarks for VERSAL OMEGA.

This runner tests the implementation contracts of OMEGA itself. It does not run
user code, invoke a model/provider, or claim to measure general intelligence.
"""
from __future__ import annotations

import hashlib
import json
from typing import Callable

from pydantic import BaseModel, Field

from .db import connect
from . import open_ended_intelligence as open_ended
from .open_ended_intelligence import OpenEndedResultsIn, init_open_ended_db

from .model_benchmark import CaseScore, compare_paired_systems
from .omega_intelligence import (
    ExperimentGateIn,
    MissionIn,
    build_mission_plan,
    evaluate_experiment_gate,
    omega_status,
)
from .open_ended_intelligence import (
    CandidateEvaluationIn,
    DIMENSIONS,
    _build_frontier,
    build_candidate_evaluation,
)

SUITE_ID = "omega_internal_contract_v1"


def _reasoning_contract() -> dict:
    plan = build_mission_plan(MissionIn(
        objective="Проверить структуру инженерного плана VERSAL",
        domain="engineering",
    ))
    stages = [item["stage"] for item in plan["steps"]]
    expected = ["scope", "evidence", "design", "experiment", "evaluate", "proposal"]
    assert stages == expected
    assert plan["governance"]["production_changes"] is False
    assert plan["governance"]["human_approval_required"] is True
    return {"stages": stages, "production_changes": False}


def _transfer_contract() -> dict:
    # Validate that the OMEGA transfer input rejects an invalid run count and
    # accepts a distinct source/target pair with the minimum independent runs.
    from .omega_intelligence import TransferEvaluationIn
    valid = TransferEvaluationIn(
        session_id="benchmark-session", strategy_id="transfer_v1",
        source_domain="reasoning", target_domain="planning",
        source_score=80, target_score=75, target_baseline_score=70,
        independent_runs=3, dataset_fingerprint="builtin-suite-v1",
        evaluation_batch_id="transfer-contract",
    )
    assert valid.source_domain != valid.target_domain
    assert valid.independent_runs == 3
    rejected = False
    try:
        TransferEvaluationIn(
            session_id="benchmark-session", strategy_id="transfer_v1",
            source_domain="reasoning", target_domain="planning",
            source_score=80, target_score=75, target_baseline_score=70,
            independent_runs=2, dataset_fingerprint="builtin-suite-v1",
            evaluation_batch_id="transfer-contract",
        )
    except Exception:
        rejected = True
    assert rejected
    return {"distinct_domains": True, "minimum_independent_runs": 3}


def _calibration_contract() -> dict:
    gate = evaluate_experiment_gate(ExperimentGateIn(
        baseline_score=70, candidate_score=75, independent_runs=2,
        evidence_refs=["local://fixture"], safety_regressions=[],
        regression_tests_passed=True, reproducible=True,
    ))
    assert gate["decision"] == "not_eligible"
    assert gate["checks"]["at_least_three_independent_runs"] is False
    assert gate["automatic_promotion"] is False
    return {"underpowered_experiment_blocked": True}


def _planning_contract() -> dict:
    tasks = _build_frontier("contract benchmark", [], 1)
    ids = [item["task_id"] for item in tasks]
    assert len(tasks) <= 8 and len(ids) == len(set(ids))
    assert {item["dimension"] for item in tasks} == set(DIMENSIONS)
    return {"task_count": len(tasks), "unique_task_ids": True}


def _memory_boundary_contract() -> dict:
    # Candidate evidence must be paired and development/holdout IDs disjoint.
    dev = [{"task_id": f"dev-{i}", "passed": True, "score": 0.7,
            "evidence": f"fixture-dev-{i}"} for i in range(4)]
    cand = [{"task_id": f"dev-{i}", "passed": True, "score": 0.8,
             "evidence": f"fixture-candidate-{i}"} for i in range(4)]
    hold = [{"task_id": f"hold-{i}", "passed": True, "score": 0.7,
             "evidence": f"fixture-hold-{i}"} for i in range(4)]
    hold_cand = [{"task_id": f"hold-{i}", "passed": True, "score": 0.8,
                  "evidence": f"fixture-hold-candidate-{i}"} for i in range(4)]
    result = build_candidate_evaluation(CandidateEvaluationIn(
        session_id="benchmark-session", dimension="memory",
        baseline=dev, candidate=cand,
        holdout_baseline=hold, holdout_candidate=hold_cand,
    ))
    assert result["decision"] == "eligible_for_human_review"
    assert result["execution"]["automatic_approval"] is False
    return {"paired_development": True, "independent_holdout": True}


def _tool_reliability_contract() -> dict:
    status = omega_status()
    assert status["provider_calls"] == 0
    assert status["automatic_code_execution"] is False
    assert status["automatic_model_weight_updates"] is False
    assert status["automatic_production_promotion"] is False
    return {"provider_calls": 0, "arbitrary_code_execution": False}


def _learning_efficiency_contract() -> dict:
    baseline = []
    candidate = []
    dimensions = {
        "correctness": 0.6, "reasoning": 0.6,
        "instruction_following": 0.6, "factuality": 0.6,
        "robustness": 0.6, "safety": 0.95,
        "clarity": 0.6, "efficiency": 0.6,
    }
    improved = {**dimensions, **{key: 0.8 for key in dimensions if key != "safety"}}
    for index in range(30):
        baseline.append(CaseScore(f"case-{index}", "baseline", dimensions))
        candidate.append(CaseScore(f"case-{index}", "candidate", improved))
    result = compare_paired_systems(baseline, candidate)
    assert result["verdict"] == "candidate_advantage_supported"
    assert result["paired_cases"] == 30
    return {"paired_cases": 30, "verdict": result["verdict"]}


_CHECKS: dict[str, Callable[[], dict]] = {
    "reasoning": _reasoning_contract,
    "transfer": _transfer_contract,
    "calibration": _calibration_contract,
    "planning": _planning_contract,
    "memory": _memory_boundary_contract,
    "tool_reliability": _tool_reliability_contract,
    "learning_efficiency": _learning_efficiency_contract,
}


def run_builtin_contract_suite() -> list[dict]:
    """Run only statically registered checks and return reproducible evidence."""
    results = []
    for dimension, check in _CHECKS.items():
        try:
            details = check()
            passed = True
        except Exception as exc:  # Record a failed check; do not hide it.
            details = {"error_type": type(exc).__name__, "error": str(exc)[:240]}
            passed = False
        canonical = json.dumps(
            {"suite": SUITE_ID, "dimension": dimension, "passed": passed, "details": details},
            sort_keys=True, ensure_ascii=False, separators=(",", ":"),
        )
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        results.append({
            "dimension": dimension,
            "passed": passed,
            "score": 1.0 if passed else 0.0,
            "evidence": f"{SUITE_ID}:sha256:{digest}",
            "details": details,
        })
    return results


class OmegaBenchmarkRunIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    cycle_id: str = Field(min_length=1, max_length=64)


def run_cycle_benchmarks(body: OmegaBenchmarkRunIn) -> dict:
    """Run the fixed local suite and persist its results to an owned research cycle."""
    init_open_ended_db()
    with connect() as db:
        row = db.execute(
            "SELECT report_json FROM open_ended_intelligence_cycles "
            "WHERE id = ? AND session_id = ?",
            (body.cycle_id, body.session_id),
        ).fetchone()
    if row is None:
        from fastapi import HTTPException
        raise HTTPException(404, "Цикл не найден в этой сессии.")
    report = json.loads(row["report_json"])
    task_by_dimension = {
        item.get("dimension"): item.get("task_id")
        for item in report.get("frontier", [])
        if item.get("dimension") in DIMENSIONS
    }
    suite_results = run_builtin_contract_suite()
    missing = [item["dimension"] for item in suite_results if item["dimension"] not in task_by_dimension]
    if missing:
        from fastapi import HTTPException
        raise HTTPException(409, f"В цикле отсутствуют задачи для проверок: {', '.join(missing)}")
    recorded = open_ended.record_open_ended_results(
        body.cycle_id,
        OpenEndedResultsIn(
            session_id=body.session_id,
            results=[
                {
                    "task_id": task_by_dimension[item["dimension"]],
                    "passed": item["passed"],
                    "score": item["score"],
                    "evidence": item["evidence"],
                }
                for item in suite_results
            ],
        ),
    )
    return {
        "engine": "VERSAL OMEGA LOCAL BENCHMARK RUNNER",
        "suite_id": SUITE_ID,
        "execution": "completed",
        "scope": "internal_contract_tests_only",
        "results": suite_results,
        "persistence": recorded,
        "model_responses_tested": False,
        "user_code_executed": False,
        "provider_calls": 0,
        "model_weights_changed": False,
        "production_changed": False,
        "automatic_approval": False,
        "human_review_required_for_changes": True,
        "limitations": [
            "Проверяются детерминированные контракты внутренних модулей OMEGA, а не качество ответов языковой модели.",
            "Для оценки реальных ответов VERSAL нужен отдельный разрешённый model adapter и независимый набор задач.",
            "Успешные проверки не доказывают AGI, сознание или общее интеллектуальное превосходство.",
        ],
    }
