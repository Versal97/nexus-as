"""VERSAL Discovery Engine: bounded, evidence-gated research orchestration."""
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .research_knowledge import (
    AutonomousResearchIn,
    autonomous_research,
    client as research_client,
)
from .session_authorization import account_session_auth

router = APIRouter(prefix="/v1/discovery", tags=["VERSAL Discovery Engine"])


class DiscoveryRunIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    question: str = Field(min_length=8, max_length=3000)
    domain_id: str | None = Field(default=None, max_length=64)
    max_subquestions: int = Field(default=4, ge=2, le=4)


def init_discovery_db():
    with connect() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS discovery_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                question TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        db.execute(
            "CREATE INDEX IF NOT EXISTS discovery_runs_session_id "
            "ON discovery_runs(session_id, id)"
        )


@router.get("/status", dependencies=[Depends(account_session_auth)])
def discovery_status():
    return {
        "engine": "VERSAL DISCOVERY ENGINE",
        "version": "1.0.0",
        "status": "available" if research_client else "provider_not_configured",
        "capabilities": [
            "bounded_question_decomposition",
            "multi_source_web_research",
            "distinct_domain_evidence_gate",
            "session_scoped_pending_knowledge",
            "research_run_history",
        ],
        "limits": {
            "subquestions_min": 2,
            "subquestions_max": 4,
            "minimum_distinct_source_domains": 2,
        },
        "safety": {
            "automatic_knowledge_approval": False,
            "automatic_memory_writes": False,
            "code_execution": False,
            "model_training": False,
            "production_changes": False,
        },
    }


@router.post("/run", dependencies=[Depends(account_session_auth)])
def run_discovery(body: DiscoveryRunIn):
    """Run the existing evidence-gated research pipeline and persist its report."""
    result = autonomous_research(
        AutonomousResearchIn(
            session_id=body.session_id,
            question=body.question,
            domain_id=body.domain_id,
            max_subquestions=body.max_subquestions,
        )
    )
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO discovery_runs(session_id, question, status, result_json) "
            "VALUES (?, ?, ?, ?)",
            (
                body.session_id,
                body.question,
                result.get("status", "unknown"),
                json.dumps(result, ensure_ascii=False),
            ),
        )
        run_id = cursor.lastrowid
    return {
        "run_id": run_id,
        **result,
        "discovery_engine_version": "1.0.0",
        "run_persisted": True,
    }


@router.get("/runs", dependencies=[Depends(account_session_auth)])
def list_discovery_runs(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=20, ge=1, le=100),
):
    with connect() as db:
        rows = db.execute(
            "SELECT id, question, status, result_json, created_at "
            "FROM discovery_runs WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {
        "items": [
            {
                "id": row["id"],
                "question": row["question"],
                "status": row["status"],
                "result": json.loads(row["result_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ],
        "count": len(rows),
        "session_scoped": True,
    }
