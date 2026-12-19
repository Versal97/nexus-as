"""VERSAL LIVING BRAIN: persistent task memory and operational health.

This module adds a durable task ledger around the existing planner. It does not
execute tools or claim autonomous work has happened.
"""
import json
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/brain", tags=["living-brain"])


def init_brain_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS agent_tasks (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                task TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'planned'
                    CHECK(status IN ('planned', 'completed', 'failed', 'cancelled')),
                plan_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS agent_tasks_session_created "
            "ON agent_tasks(session_id, created_at)"
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS agent_step_runs (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                step_number INTEGER NOT NULL,
                capability TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('running', 'completed', 'failed')),
                result TEXT NOT NULL DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS agent_step_runs_task "
            "ON agent_step_runs(task_id, step_number, created_at)"
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS agent_task_execution_claims (
                task_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                claimed_at TEXT NOT NULL,
                lease_expires_at TEXT NOT NULL,
                claim_token TEXT NOT NULL DEFAULT ''
            )
        """)
        claim_columns = {
            row["name"] for row in db.execute(
                "PRAGMA table_info(agent_task_execution_claims)"
            ).fetchall()
        }
        if "claim_token" not in claim_columns:
            db.execute(
                "ALTER TABLE agent_task_execution_claims "
                "ADD COLUMN claim_token TEXT NOT NULL DEFAULT ''"
            )


def claim_task_execution(
    task_id: str, session_id: str, lease_seconds: int = 21600,
) -> str | None:
    """Atomically claim a planned task and return its unguessable fencing token."""
    if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or lease_seconds <= 0:
        raise ValueError("lease_seconds must be a positive integer")
    now = datetime.now(timezone.utc)
    claimed_at = now.isoformat()
    lease_expires_at = (now + timedelta(seconds=lease_seconds)).isoformat()
    claim_token = uuid.uuid4().hex
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        task = db.execute(
            "SELECT status FROM agent_tasks WHERE id = ? AND session_id = ?",
            (task_id, session_id),
        ).fetchone()
        if task is None or task["status"] != "planned":
            return None
        cursor = db.execute(
            """
            INSERT INTO agent_task_execution_claims
                (task_id, session_id, claimed_at, lease_expires_at, claim_token)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(task_id) DO UPDATE SET
                session_id = excluded.session_id,
                claimed_at = excluded.claimed_at,
                lease_expires_at = excluded.lease_expires_at,
                claim_token = excluded.claim_token
            WHERE agent_task_execution_claims.lease_expires_at < excluded.claimed_at
            """,
            (task_id, session_id, claimed_at, lease_expires_at, claim_token),
        )
        return claim_token if cursor.rowcount == 1 else None


def renew_task_execution_claim(
    task_id: str, session_id: str, claim_token: str, lease_seconds: int = 21600,
) -> bool:
    """Renew only the still-live claim owned by this exact execution attempt."""
    if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or lease_seconds <= 0:
        raise ValueError("lease_seconds must be a positive integer")
    now = datetime.now(timezone.utc)
    with connect() as db:
        updated = db.execute(
            """
            UPDATE agent_task_execution_claims
            SET lease_expires_at = ?
            WHERE task_id = ? AND session_id = ? AND claim_token = ?
                AND lease_expires_at >= ?
            """,
            (
                (now + timedelta(seconds=lease_seconds)).isoformat(),
                task_id, session_id, claim_token, now.isoformat(),
            ),
        )
        return updated.rowcount == 1


def release_task_execution_claim(
    task_id: str, session_id: str, claim_token: str,
) -> None:
    """Release only this execution attempt's claim; stale workers cannot release a successor."""
    with connect() as db:
        db.execute(
            "DELETE FROM agent_task_execution_claims "
            "WHERE task_id = ? AND session_id = ? AND claim_token = ?",
            (task_id, session_id, claim_token),
        )

def save_planned_task(session_id: str, task: str, plan: dict) -> str:
    task_id = str(uuid.uuid4())
    with connect() as db:
        db.execute(
            "INSERT INTO agent_tasks(id, session_id, task, status, plan_json) "
            "VALUES (?, ?, ?, 'planned', ?)",
            (task_id, session_id, task, json.dumps(plan, ensure_ascii=False)),
        )
    return task_id



def save_step_run(task_id: str, session_id: str, step_number: int, capability: str, status: str, result: str = "") -> str:
    run_id = str(uuid.uuid4())
    with connect() as db:
        db.execute(
            "INSERT INTO agent_step_runs(id, task_id, session_id, step_number, capability, status, result) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (run_id, task_id, session_id, step_number, capability, status, result[:20000]),
        )
    return run_id


def update_step_run(run_id: str, status: str, result: str = ""):
    with connect() as db:
        db.execute(
            "UPDATE agent_step_runs SET status = ?, result = ? WHERE id = ?",
            (status, result[:20000], run_id),
        )


@router.get("/status", dependencies=[Depends(auth)])
def brain_status(session_id: str = Query(default="default", min_length=1, max_length=128)):
    with connect() as db:
        messages = db.execute(
            "SELECT COUNT(*) AS count FROM chat_messages WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if session_id.startswith("u1."):
            memories = db.execute(
                "SELECT COUNT(*) AS count FROM memories WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        else:
            memories = db.execute(
                "SELECT COUNT(*) AS count FROM memories WHERE session_id IN (?, 'profile')",
                (session_id,),
            ).fetchone()
        tasks = db.execute(
            "SELECT status, COUNT(*) AS count FROM agent_tasks "
            "WHERE session_id = ? GROUP BY status",
            (session_id,),
        ).fetchall()
        pending = db.execute(
            "SELECT COUNT(*) AS count FROM learning_proposals "
            "WHERE session_id = ? AND status = 'pending'",
            (session_id,),
        ).fetchone()
    task_counts = {"planned": 0, "completed": 0, "failed": 0, "cancelled": 0}
    for row in tasks:
        if row["status"] in task_counts:
            task_counts[row["status"]] = row["count"]
    return {
        "engine": "VERSAL LIVING BRAIN",
        "session_id": session_id,
        "state": "operational",
        "systems": {
            "persistent_task_ledger": "available",
            "session_memory": "available",
            "learning_review": "human_approval_required",
            "external_action_execution": "not_enabled",
        },
        "activity": {
            "chat_messages": messages["count"],
            "memories": memories["count"],
            "tasks": task_counts,
            "learning_proposals_pending": pending["count"],
        },
    }


@router.get("/tasks/{task_id}/runs", dependencies=[Depends(auth)])
def list_step_runs(
    task_id: str,
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        task = db.execute(
            "SELECT id FROM agent_tasks WHERE id = ? AND session_id = ?",
            (task_id, session_id),
        ).fetchone()
        if not task:
            raise HTTPException(404, "Задача не найдена.")
        rows = db.execute(
            "SELECT id, step_number, capability, status, result, created_at "
            "FROM agent_step_runs WHERE task_id = ? AND session_id = ? "
            "ORDER BY created_at, step_number",
            (task_id, session_id),
        ).fetchall()
    return {"items": [dict(row) for row in rows]}


@router.get("/tasks", dependencies=[Depends(auth)])
def list_brain_tasks(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=20, ge=1, le=100),
):
    with connect() as db:
        rows = db.execute(
            "SELECT id, session_id, task, status, plan_json, created_at, updated_at "
            "FROM agent_tasks WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item["plan"] = json.loads(item.pop("plan_json"))
        except (TypeError, ValueError):
            item["plan"] = None
            item.pop("plan_json", None)
        items.append(item)
    return {"items": items, "count": len(items)}


class TaskStatusIn(BaseModel):
    status: str = Field(pattern="^(completed|failed|cancelled)$")


@router.post("/tasks/{task_id}/status", dependencies=[Depends(auth)])
def update_task_status(
    task_id: str,
    body: TaskStatusIn,
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        updated = db.execute(
            "UPDATE agent_tasks SET status = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND session_id = ? AND status = 'planned'",
            (body.status, task_id, session_id),
        )
        if updated.rowcount != 1:
            raise HTTPException(404, "Активная запланированная задача не найдена.")
    return {"updated": True, "task_id": task_id, "status": body.status}
