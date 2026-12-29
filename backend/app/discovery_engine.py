"""VERSAL Discovery Engine: free, evidence-gated intake and cross-source dossiers."""
import json
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AnyHttpUrl, BaseModel, Field

from .db import connect
from .session_authorization import account_session_auth
from .advanced_intelligence import get_domain

router = APIRouter(prefix="/v1/discovery", tags=["VERSAL Discovery Engine"])


class EvidenceSourceIn(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    url: AnyHttpUrl
    excerpt: str = Field(min_length=20, max_length=5000)


class DiscoveryRunIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    question: str = Field(min_length=8, max_length=3000)
    domain_id: str | None = Field(default=None, max_length=64)
    sources: list[EvidenceSourceIn] = Field(min_length=2, max_length=12)


def _domain(url: str) -> str:
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


def init_discovery_db():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS discovery_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
            question TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("CREATE INDEX IF NOT EXISTS discovery_runs_session_id ON discovery_runs(session_id, id)")


@router.get("/status", dependencies=[Depends(account_session_auth)])
def discovery_status():
    return {
        "engine": "VERSAL DISCOVERY ENGINE", "version": "1.0.0", "status": "available",
        "capabilities": ["multi_source_evidence_intake", "domain_diversity_gate",
                         "duplicate_source_detection", "session_scoped_pending_knowledge",
                         "persistent_discovery_history"],
        "limits": {"sources_min": 2, "sources_max": 12, "minimum_distinct_domains": 2},
        "safety": {"provider_calls": 0, "paid_api_required": False,
                   "automatic_knowledge_approval": False, "automatic_memory_writes": False,
                   "code_execution": False, "model_training": False, "production_changes": False},
        "note": "The engine evaluates user-supplied source material; it does not browse the web itself.",
    }


@router.post("/run", dependencies=[Depends(account_session_auth)])
def run_discovery(body: DiscoveryRunIn):
    """Build a bounded evidence dossier without model/provider calls."""
    if body.domain_id and get_domain(body.domain_id) is None:
        raise HTTPException(422, "Unknown research domain.")
    sources, seen_urls = [], set()
    for item in body.sources:
        url = str(item.url).rstrip("/")
        normalized = url.split("#", 1)[0]
        if normalized in seen_urls:
            continue
        seen_urls.add(normalized)
        sources.append({
            "title": item.title.strip(),
            "url": normalized,
            "domain": _domain(normalized),
            "excerpt": item.excerpt.strip(),
        })
    domains = sorted({item["domain"] for item in sources if item["domain"]})
    if sum(len(item["excerpt"]) for item in sources) > 30000:
        raise HTTPException(413, "Combined source excerpts exceed 30000 characters.")
    if len(domains) < 2:
        raise HTTPException(422, "At least two distinct source domains are required.")
    summary_parts = [
        "Discovery question: " + body.question.strip(),
        "Evidence intake contains " + str(len(sources)) + " unique source(s) across "
        + str(len(domains)) + " distinct domain(s).",
        "Source excerpts are stored as supplied and have not been independently verified.",
    ]
    for index, source in enumerate(sources, start=1):
        summary_parts.append(
            str(index) + ". " + source["title"] + " (" + source["domain"] + "): "
            + source["excerpt"]
        )
    summary = chr(10).join(summary_parts)[:14000]
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO knowledge_research(session_id, question, domain_id, summary, sources_json, status) "
            "VALUES (?, ?, ?, ?, ?, 'pending')",
            (body.session_id, body.question, body.domain_id, summary,
             json.dumps(sources, ensure_ascii=False)),
        )
        knowledge_id = cursor.lastrowid
    result = {
        "status": "pending_review", "knowledge_id": knowledge_id,
        "question": body.question, "distinct_domains": len(domains),
        "sources": sources, "source_domains": domains,
        "approval_required": True, "automatic_approval": False,
        "memory_writes": False, "provider_calls": 0, "paid_api_required": False,
        "code_execution": False, "model_training": False, "production_changes": False,
    }
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO discovery_runs(session_id, question, status, result_json) VALUES (?, ?, ?, ?)",
            (body.session_id, body.question, result["status"], json.dumps(result, ensure_ascii=False)),
        )
        run_id = cursor.lastrowid
    return {"run_id": run_id, **result, "run_persisted": True}


@router.get("/runs", dependencies=[Depends(account_session_auth)])
def list_discovery_runs(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=20, ge=1, le=100),
):
    with connect() as db:
        rows = db.execute(
            "SELECT id, question, status, result_json, created_at FROM discovery_runs "
            "WHERE session_id=? ORDER BY id DESC LIMIT ?", (session_id, limit)
        ).fetchall()
    return {"items": [{"id": row["id"], "question": row["question"], "status": row["status"],
                       "result": json.loads(row["result_json"]), "created_at": row["created_at"]}
                      for row in rows], "count": len(rows), "session_scoped": True}
