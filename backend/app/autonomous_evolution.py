"""Autonomous VERSAL learning-cycle controller and auditable evolution ledger.

The hourly GitHub Actions scheduler calls the existing /v1/learning/run-due
entry point. This module enables one bounded default-session reflection schedule
on first startup and records outcomes. It never promotes instructions, trains
model weights, changes production code, or performs external actions.
"""
from __future__ import annotations

import os
from fastapi import APIRouter, Depends, Query

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/autonomy", tags=["autonomous evolution"])

_FALSE_VALUES = {"0", "false", "no", "off"}
AUTONOMY_ENABLED = os.getenv("VERSAL_AUTONOMOUS_LEARNING_ENABLED", "true").strip().casefold() not in _FALSE_VALUES
try:
    AUTONOMY_INTERVAL_HOURS = int(os.getenv("VERSAL_AUTONOMOUS_LEARNING_INTERVAL_HOURS", "24"))
except ValueError:
    AUTONOMY_INTERVAL_HOURS = 24
if AUTONOMY_INTERVAL_HOURS not in {24, 72, 168}:
    AUTONOMY_INTERVAL_HOURS = 24


def _init_cycle_table(db) -> None:
    db.execute("""
        CREATE TABLE IF NOT EXISTS autonomous_evolution_cycles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('success', 'error')),
            proposals_created INTEGER NOT NULL DEFAULT 0,
            error_code TEXT NOT NULL DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute(
        "CREATE INDEX IF NOT EXISTS autonomous_evolution_cycles_session_id "
        "ON autonomous_evolution_cycles(session_id, id)"
    )


def init_autonomous_evolution() -> None:
    """Enable a bounded daily reflection for the default session unless disabled by config."""
    with connect() as db:
        _init_cycle_table(db)
        if AUTONOMY_ENABLED:
            # INSERT OR IGNORE preserves a user's explicit pause or custom interval.
            db.execute(
                "INSERT OR IGNORE INTO learning_schedules "
                "(session_id, enabled, interval_hours, updated_at) "
                "VALUES ('default', 1, ?, CURRENT_TIMESTAMP)",
                (AUTONOMY_INTERVAL_HOURS,),
            )


def record_autonomous_cycle(
    session_id: str,
    status: str,
    proposals_created: int = 0,
    error_code: str = "",
    connect_factory=None,
) -> None:
    """Persist a minimal outcome; never store transcripts or provider error details."""
    if status not in {"success", "error"}:
        raise ValueError("Unsupported autonomous cycle status")
    connection = connect_factory or connect
    with connection() as db:
        _init_cycle_table(db)
        db.execute(
            "INSERT INTO autonomous_evolution_cycles "
            "(session_id, status, proposals_created, error_code) VALUES (?, ?, ?, ?)",
            (session_id[:128], status, max(0, int(proposals_created)), error_code[:80]),
        )


@router.get("/status", dependencies=[Depends(auth)])
def autonomous_evolution_status(
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    """Expose the real schedule and auditable cycle history for one session."""
    with connect() as db:
        _init_cycle_table(db)
        schedule = db.execute(
            "SELECT enabled, interval_hours, last_attempt_at, last_success_at, last_error "
            "FROM learning_schedules WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        counts = db.execute(
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS successful, "
            "SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) AS failed, "
            "SUM(proposals_created) AS proposals_created "
            "FROM autonomous_evolution_cycles WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        recent = db.execute(
            "SELECT status, proposals_created, error_code, created_at "
            "FROM autonomous_evolution_cycles WHERE session_id = ? "
            "ORDER BY id DESC LIMIT 10",
            (session_id,),
        ).fetchall()

    schedule_data = dict(schedule) if schedule else {
        "enabled": 0, "interval_hours": AUTONOMY_INTERVAL_HOURS,
        "last_attempt_at": None, "last_success_at": None, "last_error": "",
    }
    count_data = dict(counts) if counts else {}
    return {
        "engine": "VERSAL AUTONOMOUS EVOLUTION",
        "version": "1.0.0",
        "session_id": session_id,
        "enabled": bool(schedule_data["enabled"]),
        "interval_hours": schedule_data["interval_hours"],
        "schedule": {
            "last_attempt_at": schedule_data["last_attempt_at"],
            "last_success_at": schedule_data["last_success_at"],
            "last_error": schedule_data["last_error"],
        },
        "cycles": {
            "total": count_data.get("total") or 0,
            "successful": count_data.get("successful") or 0,
            "failed": count_data.get("failed") or 0,
            "proposals_created": count_data.get("proposals_created") or 0,
            "recent": [dict(row) for row in recent],
        },
        "autonomy": {
            "scheduled_reflection": True,
            "research_requires_per_cycle_approval": False,
            "proposal_creation_requires_per_cycle_approval": False,
            "instruction_promotion_requires_human_approval": True,
            "model_weight_training": False,
            "production_code_changes": False,
            "external_actions": False,
        },
        "scheduler_note": (
            "The repository has an hourly GitHub Actions trigger. Actual execution "
            "also requires the scheduler secrets and a reachable deployed API."
        ),
    }
