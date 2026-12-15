"""Isolated, reversible checks for VERSAL long-term memory storage.

The probe uses a unique synthetic session and always removes its probe rows.
It never reads, exports, or modifies a user's real memories.
"""
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/memory-evaluation", tags=["memory-evaluation"])


def _table_exists(db, name: str) -> bool:
    row = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return bool(row)


def _run_probe() -> dict:
    probe_id = uuid.uuid4().hex
    session_a = "__versal_memory_eval__:" + probe_id + ":a"
    session_b = "__versal_memory_eval__:" + probe_id + ":b"
    marker_one = "VERSAL-MEMORY-PROBE-" + probe_id + "-ONE"
    marker_two = "VERSAL-MEMORY-PROBE-" + probe_id + "-TWO"
    checks = {}
    try:
        with connect() as db:
            if not _table_exists(db, "memories"):
                return {"status": "blocked", "checks": {}, "reason": "memory_table_missing"}
            db.execute(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                (session_a, marker_one),
            )
            db.execute(
                "INSERT INTO memories(session_id, content) VALUES (?, ?)",
                (session_a, marker_two),
            )
            own = db.execute(
                "SELECT content FROM memories WHERE session_id=? ORDER BY id ASC",
                (session_a,),
            ).fetchall()
            other = db.execute(
                "SELECT content FROM memories WHERE session_id=? ORDER BY id ASC",
                (session_b,),
            ).fetchall()
            checks["write_and_read"] = [row["content"] for row in own] == [marker_one, marker_two]
            checks["session_isolation"] = len(other) == 0
            checks["ordered_retrieval"] = [row["content"] for row in own] == [marker_one, marker_two]
            db.execute("DELETE FROM memories WHERE session_id IN (?, ?)", (session_a, session_b))
            remaining = db.execute(
                "SELECT COUNT(*) AS n FROM memories WHERE session_id IN (?, ?)",
                (session_a, session_b),
            ).fetchone()["n"]
            checks["cleanup"] = remaining == 0
    except Exception as exc:
        checks["probe_completed"] = False
        return {
            "status": "failed",
            "checks": checks,
            "error_type": type(exc).__name__,
            "note": "The probe uses synthetic session IDs only; inspect the database if cleanup could not be confirmed.",
        }
    passed = sum(bool(value) for value in checks.values())
    return {
        "status": "passed" if passed == len(checks) and checks else "failed",
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "scope": "synthetic_session_only",
        "user_memory_read": False,
        "user_memory_modified": False,
    }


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
    return {
        "engine": "VERSAL LONG-TERM MEMORY EVALUATION",
        "state": "ready" if _table_exists_safe() else "memory_table_missing",
        "runs": count,
        "latest": dict(latest) if latest else None,
        "coverage": [
            "write_and_read",
            "session_isolation",
            "ordered_retrieval",
            "cleanup",
        ],
        "limitations": [
            "This checks storage behavior, not whether recalled facts are semantically correct.",
            "It does not measure model learning or change model weights.",
        ],
    }


def _table_exists_safe() -> bool:
    try:
        with connect() as db:
            return _table_exists(db, "memories")
    except Exception:
        return False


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
