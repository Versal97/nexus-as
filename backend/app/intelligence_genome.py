"""VERSAL Intelligence Genome: append-only, session-scoped evolution evidence.

Stores hypotheses, discoveries, skills, failures, architecture changes and benchmark
records with provenance. It is an evidence ledger, not an autonomous model trainer.
"""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/intelligence-genome", tags=["VERSAL Intelligence Genome"])

EventType = Literal[
    "hypothesis", "experiment", "skill", "failure",
    "discovery", "architecture", "benchmark",
]


class GenomeEventIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    event_type: EventType
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(min_length=3, max_length=3000)
    evidence: str = Field(default="", max_length=3000)
    source_ref: str = Field(default="", max_length=500)
    confidence: float = Field(default=0.5, ge=0, le=1)
    tags: list[str] = Field(default_factory=list, max_length=12)


class BenchmarkRecordIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    suite: str = Field(min_length=2, max_length=120)
    baseline_version: str = Field(min_length=1, max_length=80)
    candidate_version: str = Field(min_length=1, max_length=80)
    metrics: dict[str, float] = Field(min_length=1, max_length=30)
    outcome: Literal["improved", "regressed", "mixed", "inconclusive"]
    evidence: str = Field(min_length=3, max_length=3000)
    source_ref: str = Field(default="", max_length=500)


def init_intelligence_genome_db() -> None:
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS intelligence_genome_events (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                evidence TEXT NOT NULL DEFAULT '',
                source_ref TEXT NOT NULL DEFAULT '',
                confidence REAL NOT NULL,
                tags_json TEXT NOT NULL DEFAULT '[]',
                fingerprint TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, fingerprint)
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS intelligence_genome_events_session "
            "ON intelligence_genome_events(session_id, created_at DESC)"
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS intelligence_genome_benchmarks (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                suite TEXT NOT NULL,
                baseline_version TEXT NOT NULL,
                candidate_version TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                outcome TEXT NOT NULL,
                evidence TEXT NOT NULL,
                source_ref TEXT NOT NULL DEFAULT '',
                fingerprint TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, fingerprint)
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS intelligence_genome_benchmarks_session "
            "ON intelligence_genome_benchmarks(session_id, created_at DESC)"
        )


def _fingerprint(parts: list[str]) -> str:
    payload = "\\x1f".join(parts).casefold().strip()
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _json_or_default(value: str, fallback):
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


@router.post("/events", dependencies=[Depends(auth)])
def record_genome_event(body: GenomeEventIn):
    """Record a deduplicated evolution fact or hypothesis with explicit provenance."""
    fingerprint = _fingerprint([
        body.event_type, body.title, body.summary, body.source_ref
    ])
    event_id = str(uuid.uuid4())
    with connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO intelligence_genome_events "
            "(id, session_id, event_type, title, summary, evidence, source_ref, "
            "confidence, tags_json, fingerprint) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (event_id, body.session_id, body.event_type, body.title, body.summary,
             body.evidence, body.source_ref, body.confidence,
             json.dumps(list(dict.fromkeys(body.tags)), ensure_ascii=False), fingerprint),
        )
        row = db.execute(
            "SELECT id, event_type, title, summary, evidence, source_ref, confidence, "
            "tags_json, created_at FROM intelligence_genome_events "
            "WHERE session_id = ? AND fingerprint = ?",
            (body.session_id, fingerprint),
        ).fetchone()
    if not row:
        raise HTTPException(500, "Genome event could not be persisted.")
    item = dict(row)
    item["tags"] = _json_or_default(item.pop("tags_json"), [])
    return {"created": item["id"] == event_id, "event": item}


@router.get("/events", dependencies=[Depends(auth)])
def list_genome_events(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    event_type: EventType | None = None,
    limit: int = Query(default=50, ge=1, le=100),
):
    with connect() as db:
        if event_type:
            rows = db.execute(
                "SELECT id, event_type, title, summary, evidence, source_ref, confidence, "
                "tags_json, created_at FROM intelligence_genome_events "
                "WHERE session_id = ? AND event_type = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, event_type, limit),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id, event_type, title, summary, evidence, source_ref, confidence, "
                "tags_json, created_at FROM intelligence_genome_events "
                "WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) AS n FROM intelligence_genome_events WHERE session_id = ?",
            (session_id,),
        ).fetchone()["n"]
    items = []
    for row in rows:
        item = dict(row)
        item["tags"] = _json_or_default(item.pop("tags_json"), [])
        items.append(item)
    return {"session_id": session_id, "count": len(items), "total": total, "items": items}


@router.post("/benchmarks", dependencies=[Depends(auth)])
def record_benchmark(body: BenchmarkRecordIn):
    """Persist measured benchmark evidence; metric semantics remain suite-defined."""
    if body.baseline_version == body.candidate_version:
        raise HTTPException(422, "Baseline and candidate versions must differ.")
    metrics = {}
    for key, value in body.metrics.items():
        if not key.strip() or len(key) > 80 or not math.isfinite(value):
            raise HTTPException(422, "Metric names and values must be finite and valid.")
        metrics[key] = value
    metrics_json = json.dumps(metrics, ensure_ascii=False, sort_keys=True, allow_nan=False)
    fingerprint = _fingerprint([
        body.suite, body.baseline_version, body.candidate_version,
        metrics_json, body.outcome, body.source_ref,
    ])
    benchmark_id = str(uuid.uuid4())
    with connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO intelligence_genome_benchmarks "
            "(id, session_id, suite, baseline_version, candidate_version, metrics_json, "
            "outcome, evidence, source_ref, fingerprint) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (benchmark_id, body.session_id, body.suite, body.baseline_version,
             body.candidate_version, metrics_json, body.outcome, body.evidence,
             body.source_ref, fingerprint),
        )
        row = db.execute(
            "SELECT id, suite, baseline_version, candidate_version, metrics_json, "
            "outcome, evidence, source_ref, created_at FROM intelligence_genome_benchmarks "
            "WHERE session_id = ? AND fingerprint = ?",
            (body.session_id, fingerprint),
        ).fetchone()
    if not row:
        raise HTTPException(500, "Benchmark record could not be persisted.")
    item = dict(row)
    item["metrics"] = _json_or_default(item.pop("metrics_json"), {})
    return {"created": item["id"] == benchmark_id, "benchmark": item,
            "production_promotion": False}


@router.get("/benchmarks", dependencies=[Depends(auth)])
def list_benchmarks(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=50, ge=1, le=100),
):
    with connect() as db:
        rows = db.execute(
            "SELECT id, suite, baseline_version, candidate_version, metrics_json, "
            "outcome, evidence, source_ref, created_at "
            "FROM intelligence_genome_benchmarks WHERE session_id = ? "
            "ORDER BY created_at DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) AS n FROM intelligence_genome_benchmarks WHERE session_id = ?",
            (session_id,),
        ).fetchone()["n"]
    items = []
    for row in rows:
        item = dict(row)
        item["metrics"] = _json_or_default(item.pop("metrics_json"), {})
        items.append(item)
    return {"session_id": session_id, "count": len(items), "total": total, "items": items}


@router.get("/status", dependencies=[Depends(auth)])
def intelligence_genome_status(
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    with connect() as db:
        events = db.execute(
            "SELECT COUNT(*) AS n FROM intelligence_genome_events WHERE session_id = ?",
            (session_id,),
        ).fetchone()["n"]
        benchmarks = db.execute(
            "SELECT COUNT(*) AS n FROM intelligence_genome_benchmarks WHERE session_id = ?",
            (session_id,),
        ).fetchone()["n"]
        by_type = db.execute(
            "SELECT event_type, COUNT(*) AS n FROM intelligence_genome_events "
            "WHERE session_id = ? GROUP BY event_type ORDER BY event_type",
            (session_id,),
        ).fetchall()
    return {
        "engine": "VERSAL INTELLIGENCE GENOME",
        "version": "1.0.0",
        "session_id": session_id,
        "events": events,
        "benchmarks": benchmarks,
        "events_by_type": {row["event_type"]: row["n"] for row in by_type},
        "append_only": True,
        "deduplication": "session-scoped content fingerprint",
        "claims": {
            "independent_source_verification": False,
            "model_weight_training": False,
            "automatic_production_promotion": False,
        },
    }
