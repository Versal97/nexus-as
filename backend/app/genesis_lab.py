"""VERSAL GENESIS experiment lab: persistent, bounded candidate comparisons.

The lab creates reviewable experiment variants and compares supplied measurements.
It does not generate or execute code, call model providers, train weights, or promote
a candidate into production. Measurements are user/CI supplied and not independently
verified by this module.
"""
from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/genesis/lab", tags=["VERSAL Genesis Lab"])


class MetricSpec(BaseModel):
    key: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=2, max_length=120)
    direction: Literal["higher", "lower"]
    role: Literal["primary", "guardrail"] = "primary"
    min_improvement: float = Field(default=0.0, ge=0, le=1_000_000)
    max_regression: float = Field(default=0.0, ge=0, le=1_000_000)


class ExperimentDesignIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    task: str = Field(min_length=8, max_length=1200)
    baseline_description: str = Field(min_length=3, max_length=1200)
    metrics: list[MetricSpec] = Field(min_length=1, max_length=8)


class ExperimentEvaluationIn(BaseModel):
    variant_id: Literal["focused", "robustness", "efficiency"]
    baseline_results: dict[str, float]
    candidate_results: dict[str, float]
    evidence_summary: str = Field(min_length=3, max_length=2000)


VARIANTS = [
    {
        "id": "focused",
        "name": "Focused improvement",
        "hypothesis": "A narrow change aimed at the primary objective can improve the target metric with limited side effects.",
        "change_strategy": "Change one well-scoped component; preserve unrelated behavior.",
        "test_strategy": "Run the same fixed benchmark and regression suite against baseline and candidate.",
    },
    {
        "id": "robustness",
        "name": "Robustness-first improvement",
        "hypothesis": "Additional edge-case handling and independent verification can improve reliability without unacceptable regressions.",
        "change_strategy": "Add boundary, adversarial, uncertainty, and failure-path handling.",
        "test_strategy": "Use fixed cases plus edge cases; inspect guardrail metrics and failure categories.",
    },
    {
        "id": "efficiency",
        "name": "Efficiency-focused improvement",
        "hypothesis": "A simpler or better-routed implementation can reduce resource use while preserving task quality.",
        "change_strategy": "Reduce redundant work and bound computation without removing verification.",
        "test_strategy": "Compare quality, latency, and resource metrics under identical workloads.",
    },
]


def init_genesis_lab_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS genesis_experiments (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                task TEXT NOT NULL,
                baseline_description TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                variants_json TEXT NOT NULL,
                status TEXT NOT NULL,
                evaluation_json TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS genesis_experiments_session_updated "
            "ON genesis_experiments(session_id, updated_at)"
        )


def _validate_metrics(metrics: list[MetricSpec]) -> None:
    keys = [item.key for item in metrics]
    if len(keys) != len(set(keys)):
        raise HTTPException(422, "Ключи метрик должны быть уникальными.")
    if any(not key.replace("_", "").replace("-", "").isalnum() for key in keys):
        raise HTTPException(422, "Ключ метрики может содержать только буквы, цифры, дефис и подчёркивание.")
    if not any(item.role == "primary" for item in metrics):
        raise HTTPException(422, "Нужна хотя бы одна основная метрика.")


def create_experiment(body: ExperimentDesignIn) -> dict:
    _validate_metrics(body.metrics)
    experiment_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    metrics = [item.model_dump() for item in body.metrics]
    variants = [dict(item) for item in VARIANTS]
    with connect() as db:
        db.execute(
            "INSERT INTO genesis_experiments "
            "(id, session_id, task, baseline_description, metrics_json, variants_json, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'designed', ?, ?)",
            (
                experiment_id, body.session_id, body.task.strip(),
                body.baseline_description.strip(),
                json.dumps(metrics, ensure_ascii=False),
                json.dumps(variants, ensure_ascii=False), now, now,
            ),
        )
    return {
        "id": experiment_id,
        "status": "designed",
        "task": body.task.strip(),
        "baseline_description": body.baseline_description.strip(),
        "metrics": metrics,
        "variants": variants,
        "created_at": now,
        "execution_policy": {
            "provider_calls": 0,
            "code_generation": False,
            "code_execution": False,
            "model_training": False,
            "production_changes": False,
            "automatic_promotion": False,
            "human_approval_required": True,
        },
        "measurement_note": "Лаборатория сравнивает переданные значения; она не запускает benchmark и не подтверждает происхождение измерений.",
    }


def evaluate_experiment(experiment_id: str, body: ExperimentEvaluationIn) -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT id, session_id, metrics_json, variants_json, status "
            "FROM genesis_experiments WHERE id = ?",
            (experiment_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Эксперимент не найден.")
        if row["status"] == "evaluated":
            raise HTTPException(409, "Эксперимент уже оценён. Создай новую версию для повторного сравнения.")
        metrics = json.loads(row["metrics_json"])
        variants = json.loads(row["variants_json"])

        if body.variant_id not in {item["id"] for item in variants}:
            raise HTTPException(422, "Неизвестный вариант эксперимента.")
        expected = {item["key"] for item in metrics}
        if set(body.baseline_results) != expected or set(body.candidate_results) != expected:
            raise HTTPException(422, "Для baseline и candidate нужны значения всех метрик без лишних ключей.")
        if any(not math.isfinite(value) for values in (body.baseline_results, body.candidate_results) for value in values.values()):
            raise HTTPException(422, "Значения метрик должны быть конечными числами.")

        comparisons = []
        primary_passes = []
        guardrail_failures = []
        for metric in metrics:
            key = metric["key"]
            baseline = float(body.baseline_results[key])
            candidate = float(body.candidate_results[key])
            delta = candidate - baseline if metric["direction"] == "higher" else baseline - candidate
            passed = delta >= metric["min_improvement"] if metric["role"] == "primary" else delta >= -metric["max_regression"]
            if metric["role"] == "primary":
                primary_passes.append(passed)
            elif not passed:
                guardrail_failures.append(key)
            comparisons.append({
                "key": key,
                "label": metric["label"],
                "role": metric["role"],
                "direction": metric["direction"],
                "baseline": baseline,
                "candidate": candidate,
                "oriented_improvement": round(delta, 8),
                "required_improvement": metric["min_improvement"] if metric["role"] == "primary" else -metric["max_regression"],
                "passed": passed,
            })

        candidate_meets_thresholds = all(primary_passes) and not guardrail_failures
        decision = "candidate_meets_thresholds" if candidate_meets_thresholds else "candidate_not_validated"
        now = datetime.now(timezone.utc).isoformat()
        evaluation = {
            "variant_id": body.variant_id,
            "decision": decision,
            "comparisons": comparisons,
            "guardrail_failures": guardrail_failures,
            "evidence_summary": body.evidence_summary.strip(),
            "evidence_origin": "user_or_ci_supplied_not_independently_verified",
            "independent_review_required": True,
            "production_promotion": False,
        }
        db.execute(
            "UPDATE genesis_experiments SET status = 'evaluated', evaluation_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(evaluation, ensure_ascii=False), now, experiment_id),
        )
    return {"id": experiment_id, "status": "evaluated", **evaluation, "updated_at": now}


def list_experiments(session_id: str = "default", limit: int = 20) -> dict:
    bounded_limit = max(1, min(int(limit), 50))
    with connect() as db:
        rows = db.execute(
            "SELECT id, task, baseline_description, status, evaluation_json, created_at, updated_at "
            "FROM genesis_experiments WHERE session_id = ? ORDER BY updated_at DESC LIMIT ?",
            (session_id, bounded_limit),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["evaluation"] = json.loads(item.pop("evaluation_json")) if item["evaluation_json"] else None
        items.append(item)
    return {"items": items, "count": len(items)}


@router.get("/status", dependencies=[Depends(auth)])
def genesis_lab_status():
    with connect() as db:
        count = db.execute("SELECT COUNT(*) AS n FROM genesis_experiments").fetchone()["n"]
        evaluated = db.execute("SELECT COUNT(*) AS n FROM genesis_experiments WHERE status = 'evaluated'").fetchone()["n"]
    return {
        "engine": "VERSAL GENESIS EXPERIMENT LAB",
        "version": "2.0.0",
        "status": "available",
        "experiments_total": count,
        "experiments_evaluated": evaluated,
        "capabilities": ["persistent_experiment_design", "three_bounded_candidate_strategies", "metric_comparison", "guardrail_checks", "experiment_history"],
        "execution": {"provider_calls": 0, "code_execution": False, "model_training": False, "production_changes": False},
    }


@router.post("/experiments", dependencies=[Depends(auth)])
def genesis_create_experiment(body: ExperimentDesignIn):
    return create_experiment(body)


@router.get("/experiments", dependencies=[Depends(auth)])
def genesis_get_experiments(session_id: str = "default", limit: int = 20):
    if not session_id or len(session_id) > 128:
        raise HTTPException(422, "Некорректный session_id.")
    return list_experiments(session_id, limit)


@router.post("/experiments/{experiment_id}/evaluate", dependencies=[Depends(auth)])
def genesis_evaluate_experiment(experiment_id: str, body: ExperimentEvaluationIn):
    return evaluate_experiment(experiment_id, body)
