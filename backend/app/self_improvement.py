"""Bounded self-improvement orchestrator for VERSAL.

Runs deterministic, provider-free regression tests and proposal-only evolution.
It never executes generated code, trains weights, edits source files, or promotes
production behavior.
"""
import json
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from .db import connect
from .security import auth
from .learning_evaluation import EvaluationIn, run_governed_learning_cycle
from .evolution_lab import EvolutionCycleIn, run_evolution_cycle

router = APIRouter(prefix="/v1/improvement", tags=["self-improvement"])
ENGINE_VERSION = "versal-safe-self-improvement-v1"


class ImprovementCycleIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)


def init_self_improvement_db() -> None:
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS self_improvement_cycles (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('completed', 'held')),
                experiment_json TEXT NOT NULL,
                governor_json TEXT NOT NULL,
                evolution_json TEXT NOT NULL DEFAULT '{}',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS self_improvement_session_created "
            "ON self_improvement_cycles(session_id, created_at)"
        )


def run_self_improvement_cycle(session_id: str) -> dict:
    """Test first; only a perfect local suite may generate new proposals."""
    result = run_governed_learning_cycle(EvaluationIn(session_id=session_id))
    experiment = result.get("experiment", {})
    governor = result.get("governor", {})
    status = "completed" if governor.get("decision") == "eligible_for_review" else "held"
    evolution = {}
    if status == "completed":
        evolution = run_evolution_cycle(
            EvolutionCycleIn(session_id=session_id, trigger_type="manual")
        )
    cycle_id = str(uuid.uuid4())
    with connect() as db:
        db.execute(
            "INSERT INTO self_improvement_cycles "
            "(id, session_id, status, experiment_json, governor_json, evolution_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (cycle_id, session_id, status,
             json.dumps(experiment, ensure_ascii=False),
             json.dumps(governor, ensure_ascii=False),
             json.dumps(evolution, ensure_ascii=False)),
        )
    return {
        "cycle_id": cycle_id, "engine": ENGINE_VERSION, "status": status,
        "experiment": experiment, "governor": governor, "evolution": evolution,
        "autonomy": {
            "automatic_diagnostics": True,
            "automatic_regression_tests": True,
            "automatic_weakness_detection": status == "completed",
            "automatic_improvement_proposals": status == "completed",
            "automatic_source_changes": False,
            "automatic_code_execution": False,
            "automatic_model_training": False,
            "automatic_production_promotion": False,
            "provider_calls": 0, "paid_services_enabled": False,
            "human_review_required_for_behavior_changes": True,
        },
    }


@router.get("/status", dependencies=[Depends(auth)])
def self_improvement_status(
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        total = db.execute(
            "SELECT COUNT(*) AS n FROM self_improvement_cycles WHERE session_id=?",
            (session_id,),
        ).fetchone()["n"]
        latest = db.execute(
            "SELECT id, status, created_at FROM self_improvement_cycles "
            "WHERE session_id=? ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    return {
        "engine": ENGINE_VERSION, "state": "ready",
        "cycles_completed_or_held": total,
        "latest_cycle": dict(latest) if latest else None,
        "provider_calls": 0, "paid_services_enabled": False,
        "capabilities": {
            "deterministic_self_audit": True, "regression_testing": True,
            "weakness_detection_from_aggregated_scores": True,
            "improvement_proposal_generation": True,
            "isolated_candidate_validation": True,
            "automatic_source_modification": False,
            "automatic_weight_training": False,
            "automatic_production_promotion": False,
            "human_review_for_behavior_changes": True,
        },
    }


@router.post("/cycle", dependencies=[Depends(auth)])
def self_improvement_cycle(body: ImprovementCycleIn):
    return run_self_improvement_cycle(body.session_id)


@router.get("/history", dependencies=[Depends(auth)])
def self_improvement_history(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=10, ge=1, le=50),
):
    with connect() as db:
        rows = db.execute(
            "SELECT id, status, experiment_json, governor_json, evolution_json, created_at "
            "FROM self_improvement_cycles WHERE session_id=? "
            "ORDER BY created_at DESC LIMIT ?", (session_id, limit),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        for key in ("experiment", "governor", "evolution"):
            try:
                item[key] = json.loads(item.pop(key + "_json"))
            except (TypeError, ValueError):
                item[key] = {}
                item.pop(key + "_json", None)
        items.append(item)
    return {"items": items, "count": len(items)}
