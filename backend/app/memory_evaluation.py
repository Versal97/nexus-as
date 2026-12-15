"""Isolated, reversible checks for VERSAL memory storage.

Only synthetic, uniquely namespaced rows are written or deleted. User memory
contents are never selected, exported, or modified by this diagnostic.
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/memory-evaluation", tags=["memory-evaluation"])


def _memory_table_ready(db) -> bool:
    try:
        db.execute("SELECT 1 FROM memories LIMIT 0")
        return True
    except Exception:
        return False


def _run_probe() -> dict:
    probe_id = uuid.uuid4().hex
    session_a = "__versal_memory_eval__:" + probe_id + ":a"
    session_b = "__versal_memory_eval__:" + probe_id + ":b"
    marker_one = "VERSAL-MEMORY-PROBE-" + probe_id + "-ONE"
    marker_two = "VERSAL-MEMORY-PROBE-" + probe_id + "-TWO"
    checks = {}
    error_type = None
    cleanup_confirmed = False
    table_ready = False
    try:
        with connect() as db:
            table_ready = _memory_table_ready(db)
            if not table_ready:
                raise RuntimeError("memory_table_missing")
            db.execute(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                (session_a, marker_one),
            )
            db.execute(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                (session_a, marker_two),
            )
        # A fresh connection proves committed persistence.
        with connect() as db:
            own = db.execute(
                "SELECT content FROM memories WHERE session_id=? ORDER BY id ASC",
                (session_a,),
            ).fetchall()
            other = db.execute(
                "SELECT content FROM memories WHERE session_id=? ORDER BY id ASC",
                (session_b,),
            ).fetchall()
            values = [row["content"] for row in own]
            checks["committed_write_and_read"] = values == [marker_one, marker_two]
            checks["session_isolation"] = len(other) == 0
            checks["ordered_retrieval"] = values == [marker_one, marker_two]
    except Exception as exc:
        error_type = type(exc).__name__
        checks["probe_completed"] = False
    finally:
        if table_ready:
            try:
                with connect() as db:
                    db.execute(
                        "DELETE FROM memories WHERE session_id IN (?, ?)",
                        (session_a, session_b),
                    )
                    remaining = db.execute(
                        "SELECT COUNT(*) AS n FROM memories WHERE session_id IN (?, ?)",
                        (session_a, session_b),
                    ).fetchone()["n"]
                    cleanup_confirmed = remaining == 0
            except Exception as exc:
                error_type = error_type or type(exc).__name__
        checks["cleanup"] = cleanup_confirmed

    passed = sum(bool(value) for value in checks.values())
    result = {
        "status": "passed" if checks and passed == len(checks) else "failed",
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "scope": "synthetic_session_only",
        "user_memory_read": False,
        "user_memory_modified": False,
    }
    if error_type:
        result["error_type"] = error_type
    return result


def init_memory_evaluation_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS memory_evaluation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                status TEXT NOT NULL,
                checks_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)


@router.get("/status", dependencies=[Depends(auth)])
def memory_evaluation_status():
    with connect() as db:
        count = db.execute(
            "SELECT COUNT(*) AS n FROM memory_evaluation_runs"
        ).fetchone()["n"]
        latest = db.execute(
            "SELECT status, created_at FROM memory_evaluation_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        memory_ready = _memory_table_ready(db)
    return {
        "engine": "VERSAL LONG-TERM MEMORY EVALUATION",
        "state": "ready" if memory_ready else "memory_table_missing",
        "runs": count,
        "latest": dict(latest) if latest else None,
        "coverage": [
            "committed_write_and_read",
            "session_isolation",
            "ordered_retrieval",
            "cleanup",
        ],
        "limitations": [
            "Storage checks do not prove semantic recall or factual accuracy.",
            "This does not train a model or change model weights.",
        ],
    }


@router.post("/run", dependencies=[Depends(auth)])
def run_memory_evaluation():
    result = _run_probe()
    with connect() as db:
        db.execute(
            "INSERT INTO memory_evaluation_runs(status, checks_json) VALUES (?, ?)",
            (result["status"], json.dumps(result, ensure_ascii=False)),
        )
    return result


@router.get("/history", dependencies=[Depends(auth)])
def memory_evaluation_history(limit: int = Query(default=10, ge=1, le=50)):
    with connect() as db:
        rows = db.execute(
            "SELECT id, status, checks_json, created_at FROM memory_evaluation_runs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item["result"] = json.loads(item.pop("checks_json"))
        except (TypeError, ValueError):
            item["result"] = {}
            item.pop("checks_json", None)
        items.append(item)
    return {"items": items, "count": len(items)}
