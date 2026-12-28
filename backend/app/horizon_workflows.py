"""Persistent, evidence-gated workflow tracker for VERSAL Cognitive Horizons.

This module coordinates existing module outputs by validating their persisted
records. It never silently invokes providers, writes memories, executes code,
or deploys candidates.
"""
from __future__ import annotations

import json
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .horizon_engine import HorizonPlanIn, build_horizon_plan
from .security import auth
from .session_authorization import account_session_auth

router = APIRouter(prefix="/v1/horizons/workflows", tags=["VERSAL Horizon Workflows"])

STAGE_NAMES = {
    1: "plan",
    2: "research_record",
    3: "knowledge_approval",
    4: "mind_forge_synthesis",
    5: "mind_forge_critique",
    6: "experiment_validation",
    7: "human_release_decision",
}


class WorkflowCreateIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    objective: str = Field(min_length=3, max_length=8000)
    context: str = Field(default="", max_length=12000)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    evidence: list[str] = Field(default_factory=list, max_length=30)
    stakes: Literal["low", "normal", "high", "critical"] = "normal"


class WorkflowCheckpointIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    stage: int = Field(ge=2, le=7)
    artifact_id: str = Field(default="", max_length=128)
    decision: Literal["approve", "reject"] | None = None
    note: str = Field(default="", max_length=1000)


def init_horizon_workflows_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS horizon_workflows (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                objective TEXT NOT NULL,
                plan_json TEXT NOT NULL,
                checkpoints_json TEXT NOT NULL DEFAULT '[]',
                current_stage INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'in_progress',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS horizon_workflows_session_updated "
            "ON horizon_workflows(session_id, updated_at)"
        )


def _get_workflow(db, workflow_id: str, session_id: str):
    row = db.execute(
        "SELECT * FROM horizon_workflows WHERE id=? AND session_id=?",
        (workflow_id, session_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Рабочий процесс не найден в этой сессии.")
    return row


def _verify_artifact(
    db, stage: int, artifact_id: str, session_id: str, owner_id: str | None = None
):
    if not artifact_id:
        raise HTTPException(422, "Для этого этапа требуется ID сохранённого результата.")
    if stage == 2:
        row = db.execute(
            "SELECT status FROM knowledge_research WHERE id=? AND session_id=?",
            (artifact_id, session_id),
        ).fetchone()
        if not row or row["status"] not in {"pending", "approved"}:
            raise HTTPException(422, "Этап исследования требует существующую запись Knowledge Research.")
        return {"artifact_type": "knowledge_research", "artifact_id": artifact_id, "artifact_status": row["status"]}
    if stage == 3:
        row = db.execute(
            "SELECT status FROM knowledge_research WHERE id=? AND session_id=?",
            (artifact_id, session_id),
        ).fetchone()
        if not row or row["status"] != "approved":
            raise HTTPException(422, "Передача в синтез разрешена только после одобрения исследования.")
        return {"artifact_type": "approved_knowledge", "artifact_id": artifact_id, "artifact_status": "approved"}
    if stage == 4:
        row = db.execute(
            "SELECT status FROM mind_forge_items WHERE id=? AND session_id=?",
            (artifact_id, session_id),
        ).fetchone()
        if not row or row["status"] != "pending":
            raise HTTPException(422, "Этап синтеза требует сохранённое предложение Mind Forge со статусом pending.")
        return {"artifact_type": "mind_forge_item", "artifact_id": artifact_id, "artifact_status": "pending"}
    if stage == 5:
        row = db.execute(
            "SELECT status, critique_json FROM mind_forge_items WHERE id=? AND session_id=?",
            (artifact_id, session_id),
        ).fetchone()
        if not row or row["status"] != "pending" or not row["critique_json"]:
            raise HTTPException(422, "Этап критики требует pending-предложение Mind Forge с сохранённой критикой.")
        return {"artifact_type": "critiqued_mind_forge_item", "artifact_id": artifact_id, "artifact_status": "critiqued"}
    if stage == 6:
        if owner_id is None:
            row = db.execute(
                "SELECT status, evidence, metric_value FROM evolution_experiments WHERE id=?",
                (artifact_id,),
            ).fetchone()
        else:
            row = db.execute(
                "SELECT status, evidence, metric_value FROM evolution_experiments "
                "WHERE id=? AND owner_id=?",
                (artifact_id, owner_id),
            ).fetchone()
        if not row or row["status"] != "validated" or not row["evidence"].strip() or not row["metric_value"].strip():
            raise HTTPException(422, "Этап оценки требует эксперимент со статусом validated, записанными доказательствами и значением метрики.")
        return {"artifact_type": "validated_experiment", "artifact_id": artifact_id, "artifact_status": "validated"}
    raise HTTPException(422, "Для этого этапа проверка артефакта не предусмотрена.")


@router.post("", dependencies=[Depends(account_session_auth)])
def create_workflow(body: WorkflowCreateIn):
    plan = build_horizon_plan(HorizonPlanIn(
        objective=body.objective,
        context=body.context,
        constraints=body.constraints,
        evidence=body.evidence,
        stakes=body.stakes,
        max_horizons=20,
    ))
    workflow_id = str(uuid.uuid4())
    initial = [{
        "stage": 1,
        "name": STAGE_NAMES[1],
        "status": "completed",
        "artifact_type": "horizon_plan",
        "artifact_id": workflow_id,
        "note": "План создан; внешние действия не запускались.",
    }]
    with connect() as db:
        db.execute(
            "INSERT INTO horizon_workflows(id, session_id, objective, plan_json, checkpoints_json) "
            "VALUES (?, ?, ?, ?, ?)",
            (workflow_id, body.session_id, body.objective,
             json.dumps(plan, ensure_ascii=False), json.dumps(initial, ensure_ascii=False)),
        )
    return {
        "workflow_id": workflow_id,
        "session_id": body.session_id,
        "status": "in_progress",
        "current_stage": 1,
        "completed_stages": 1,
        "next_stage": 2,
        "plan": plan,
        "checkpoints": initial,
        "automatic_execution": False,
        "provider_calls": 0,
        "memory_writes": False,
        "production_changes": False,
        "note": "Этапы 2–6 подтверждаются по сохранённым результатам соответствующих модулей. Провайдеры и эксперименты запускаются отдельными явными запросами.",
    }


@router.get("", dependencies=[Depends(account_session_auth)])
def list_workflows(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=20, ge=1, le=50),
):
    with connect() as db:
        rows = db.execute(
            "SELECT id, objective, current_stage, status, created_at, updated_at "
            "FROM horizon_workflows WHERE session_id=? ORDER BY updated_at DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows)}


@router.get("/{workflow_id}", dependencies=[Depends(account_session_auth)])
def get_workflow(
    workflow_id: str,
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        row = _get_workflow(db, workflow_id, session_id)
    return {
        "workflow_id": row["id"],
        "session_id": row["session_id"],
        "objective": row["objective"],
        "plan": json.loads(row["plan_json"]),
        "checkpoints": json.loads(row["checkpoints_json"]),
        "current_stage": row["current_stage"],
        "next_stage": row["current_stage"] + 1 if row["current_stage"] < 7 else None,
        "status": row["status"],
        "automatic_execution": False,
        "production_changes": False,
    }


@router.post("/{workflow_id}/checkpoint")
def checkpoint_workflow(
    workflow_id: str, body: WorkflowCheckpointIn, principal: dict = Depends(account_session_auth)
):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = _get_workflow(db, workflow_id, body.session_id)
        if row["status"] != "in_progress":
            raise HTTPException(409, "Рабочий процесс уже завершён; повторное изменение запрещено.")
        expected = int(row["current_stage"]) + 1
        if body.stage != expected:
            raise HTTPException(409, f"Нарушен порядок этапов: ожидается этап {expected}.")
        checkpoints = json.loads(row["checkpoints_json"])
        if body.stage == 7:
            if body.decision not in {"approve", "reject"}:
                raise HTTPException(422, "Для последнего этапа требуется явное решение approve или reject.")
            if len(body.note.strip()) < 8:
                raise HTTPException(422, "Для решения человека требуется пояснение не короче 8 символов.")
            artifact = {
                "artifact_type": "human_decision",
                "artifact_id": body.artifact_id or None,
                "decision": body.decision,
            }
            status = "human_approved_candidate" if body.decision == "approve" else "rejected"
        else:
            if body.decision is not None:
                raise HTTPException(422, "Решение approve/reject допустимо только на последнем этапе.")
            owner_id = None
            if isinstance(principal, dict) and principal.get("type") == "user":
                user_id = principal.get("user_id")
                if not isinstance(user_id, str) or not user_id:
                    raise HTTPException(403, "Не удалось определить владельца аккаунта.")
                owner_id = "user:" + user_id
            artifact = _verify_artifact(
                db, body.stage, body.artifact_id, body.session_id, owner_id
            )
            status = "in_progress"
        checkpoints.append({
            "stage": body.stage,
            "name": STAGE_NAMES[body.stage],
            "status": "completed",
            **artifact,
            "note": body.note.strip(),
        })
        cursor = db.execute(
            "UPDATE horizon_workflows SET checkpoints_json=?, current_stage=?, status=?, "
            "updated_at=CURRENT_TIMESTAMP WHERE id=? AND session_id=? AND current_stage=?",
            (json.dumps(checkpoints, ensure_ascii=False), body.stage, status,
             workflow_id, body.session_id, expected - 1),
        )
        if cursor.rowcount != 1:
            raise HTTPException(409, "Состояние процесса изменилось; обнови его и повтори.")
    return {
        "workflow_id": workflow_id,
        "completed_stage": body.stage,
        "current_stage": body.stage,
        "next_stage": body.stage + 1 if body.stage < 7 else None,
        "status": status,
        "checkpoints": checkpoints,
        "deployment_started": False,
        "production_changed": False,
        "note": "Решение человека зафиксировано. Это не разрешение на автоматический выпуск и не запуск деплоя.",
    }
