"""VERSAL LIVING BRAIN: persistent task memory and operational health.

This module adds a durable task ledger around the existing planner. It does not
execute tools or claim autonomous work has happened.
"""
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .security import auth
from .session_authorization import account_session_auth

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
            CREATE TABLE IF NOT EXISTS agent_step_execution_claims (
                task_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                step_number INTEGER NOT NULL,
                claim_token TEXT NOT NULL,
                claimed_at INTEGER NOT NULL,
                lease_expires_at INTEGER NOT NULL,
                PRIMARY KEY (task_id, step_number)
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS agent_step_execution_claims_lease "
            "ON agent_step_execution_claims(lease_expires_at)"
        )




def _is_transient_claim_write_conflict(exc: Exception) -> bool:
    """Recognize transient SQLite/Turso write-lock contention without hiding other errors."""
    import sqlite3

    code = getattr(exc, "sqlite_errorcode", None)
    if isinstance(code, int) and (code & 0xFF) in {
        sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED,
    }:
        return True
    driver_code = str(getattr(exc, "code", "") or "").upper()
    if "SQLITE_BUSY" in driver_code or "SQLITE_LOCKED" in driver_code:
        return True
    message = str(exc).casefold()
    return any(marker in message for marker in (
        "sqlite_busy", "sqlite_locked", "database is locked",
        "database is busy", "transaction is busy", "write conflict",
    ))


def begin_immediate_with_retry(db, *, attempts: int = 3) -> None:
    """Acquire an immediate write transaction with bounded retry on writer contention."""
    import time

    attempts = max(1, min(int(attempts), 5))
    for attempt in range(attempts):
        try:
            db.execute("BEGIN IMMEDIATE")
            return
        except Exception as exc:
            if not _is_transient_claim_write_conflict(exc) or attempt + 1 >= attempts:
                raise
            time.sleep(0.05 * (attempt + 1))


def claim_step_execution(
    task_id: str,
    session_id: str,
    step_number: int,
    *,
    now: int | None = None,
    lease_seconds: int = 1800,
    connect_factory=None,
) -> str | None:
    """Atomically claim one task step; retry short-lived Turso/SQLite writer contention."""
    import time

    current = int(time.time()) if now is None else int(now)
    lease = max(60, min(int(lease_seconds), 7200))
    token = uuid.uuid4().hex
    connector = connect_factory or connect
    try:
        with connector() as db:
            begin_immediate_with_retry(db)
            task = db.execute(
                "SELECT status, (SELECT status FROM agent_step_runs "
                "WHERE task_id = ? AND session_id = ? AND step_number = ? "
                "ORDER BY created_at DESC, rowid DESC LIMIT 1) AS latest_step_status "
                "FROM agent_tasks WHERE id = ? AND session_id = ?",
                (task_id, session_id, step_number, task_id, session_id),
            ).fetchone()
            if task is None:
                raise HTTPException(404, "Задача не найдена в этой сессии.")
            if task["status"] != "planned":
                raise HTTPException(409, "Эта задача уже закрыта.")
            if task["latest_step_status"] == "completed":
                raise HTTPException(409, "Этот шаг уже успешно выполнен.")
            existing = db.execute(
                "SELECT claim_token, lease_expires_at FROM agent_step_execution_claims "
                "WHERE task_id = ? AND step_number = ?",
                (task_id, step_number),
            ).fetchone()
            if existing and "lease_expires_at" in existing.keys() and int(existing["lease_expires_at"]) > current:
                return None
            db.execute(
                "INSERT INTO agent_step_execution_claims "
                "(task_id, session_id, step_number, claim_token, claimed_at, lease_expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(task_id, step_number) DO UPDATE SET "
                "session_id = excluded.session_id, claim_token = excluded.claim_token, "
                "claimed_at = excluded.claimed_at, lease_expires_at = excluded.lease_expires_at",
                (task_id, session_id, step_number, token, current, current + lease),
            )
        return token
    except Exception as exc:
        if _is_transient_claim_write_conflict(exc):
            # A contended claim is safely treated as unavailable; callers must not execute it.
            return None
        raise


def release_step_execution_claim(
    task_id: str, session_id: str, step_number: int, claim_token: str,
    connect_factory=None,
) -> None:
    """Release only the exact claim generation; stale workers cannot release a newer claim."""
    connector = connect_factory or connect
    with connector() as db:
        db.execute(
            "DELETE FROM agent_step_execution_claims "
            "WHERE task_id = ? AND session_id = ? AND step_number = ? AND claim_token = ?",
            (task_id, session_id, step_number, claim_token),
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



def save_step_run(
    task_id: str,
    session_id: str,
    step_number: int,
    capability: str,
    status: str,
    result: str = "",
    *,
    claim_token: str | None = None,
    now: int | None = None,
) -> str:
    run_id = str(uuid.uuid4())
    if not claim_token:
        raise ValueError("step_run_creation_requires_claim_token")

    import time

    current = int(time.time()) if now is None else int(now)
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO agent_step_runs(id, task_id, session_id, step_number, capability, status, result) "
            "SELECT ?, ?, ?, ?, ?, ?, ? WHERE EXISTS ("
            "SELECT 1 FROM agent_step_execution_claims WHERE task_id = ? AND session_id = ? "
            "AND step_number = ? AND claim_token = ? AND lease_expires_at > ?)",
            (
                run_id, task_id, session_id, step_number, capability, status, result[:20000],
                task_id, session_id, step_number, claim_token, current,
            ),
        )
        if getattr(cursor, "rowcount", 1) != 1:
            raise HTTPException(409, "Срок блокировки шага истёк; устаревший исполнитель не может начать запись результата.")
    return run_id


def update_step_run(
    run_id: str,
    status: str,
    result: str = "",
    *,
    task_id: str | None = None,
    session_id: str | None = None,
    step_number: int | None = None,
    claim_token: str | None = None,
    now: int | None = None,
):
    """Update a step run only while its supplied claim generation is still leased."""
    import time

    current = int(time.time()) if now is None else int(now)
    if (
        not task_id or not session_id or not isinstance(step_number, int)
        or isinstance(step_number, bool) or not claim_token
    ):
        raise ValueError("complete_step_claim_identity_required")
    with connect() as db:
        cursor = db.execute(
            "UPDATE agent_step_runs SET status = ?, result = ? "
            "WHERE id = ? AND task_id = ? AND session_id = ? AND step_number = ? "
            "AND EXISTS (SELECT 1 FROM agent_step_execution_claims "
            "WHERE task_id = ? AND session_id = ? AND step_number = ? "
            "AND claim_token = ? AND lease_expires_at > ?)",
            (
                status, result[:20000], run_id, task_id, session_id, step_number,
                task_id, session_id, step_number, claim_token, current,
            ),
        )
        if getattr(cursor, "rowcount", 1) != 1:
            raise HTTPException(409, "Срок блокировки шага истёк; устаревший исполнитель не может записать результат.")


@router.get("/status", dependencies=[Depends(account_session_auth)])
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


@router.get("/tasks/{task_id}/runs", dependencies=[Depends(account_session_auth)])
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


@router.get("/tasks", dependencies=[Depends(account_session_auth)])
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


@router.post("/tasks/{task_id}/status", dependencies=[Depends(account_session_auth)])
def update_task_status(
    task_id: str,
    body: TaskStatusIn,
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    # A caller must not close a task around an active executor. Successful
    # completion is reserved for the ledger finalizer, which verifies every
    # executable step and serializes against claim acquisition.
    if body.status == "completed":
        raise HTTPException(
            409,
            "Задача может быть завершена только после проверки журнала выполнения.",
        )
    import time

    with connect() as db:
        begin_immediate_with_retry(db)
        task = db.execute(
            "SELECT id FROM agent_tasks WHERE id = ? AND session_id = ? AND status = 'planned'",
            (task_id, session_id),
        ).fetchone()
        if task is None:
            raise HTTPException(404, "Активная запланированная задача не найдена.")
        active_claims = db.execute(
            "SELECT COUNT(*) AS count FROM agent_step_execution_claims "
            "WHERE task_id = ? AND session_id = ? AND lease_expires_at > ?",
            (task_id, session_id, int(time.time())),
        ).fetchone()["count"]
        if int(active_claims) > 0:
            raise HTTPException(
                409,
                "Нельзя закрыть задачу, пока её шаги выполняются.",
            )
        updated = db.execute(
            "UPDATE agent_tasks SET status = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND session_id = ? AND status = 'planned'",
            (body.status, task_id, session_id),
        )
        if updated.rowcount != 1:
            raise HTTPException(409, "Состояние задачи уже изменилось.")
    return {"updated": True, "task_id": task_id, "status": body.status}
