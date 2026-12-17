"""Session-isolated persistent world model for VERSAL.

Stores explicit entities, directed relations and timestamped observations.
This is a structured knowledge graph, not a live physical-world simulator.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/world-model", tags=["world-model"])


class EntityIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    entity_id: str | None = Field(default=None, min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=160)
    entity_type: str = Field(min_length=1, max_length=64)
    properties: dict[str, Any] = Field(default_factory=dict)


class RelationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    source_id: str = Field(min_length=1, max_length=128)
    target_id: str = Field(min_length=1, max_length=128)
    relation_type: str = Field(min_length=1, max_length=80)
    evidence: str = Field(default="hypothesis", pattern="^(observed|source_supported|hypothesis|assumption)$")
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class ObservationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    entity_id: str | None = Field(default=None, max_length=128)
    content: str = Field(min_length=1, max_length=4000)
    source: str = Field(default="user", min_length=1, max_length=120)
    evidence: str = Field(default="observed", pattern="^(observed|source_supported|hypothesis|assumption)$")


def init_world_model_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS world_entities (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                name TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                properties_json TEXT NOT NULL DEFAULT '{}',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS world_relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                target_id TEXT NOT NULL,
                relation_type TEXT NOT NULL,
                evidence TEXT NOT NULL,
                confidence REAL NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, source_id, target_id, relation_type)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS world_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                entity_id TEXT,
                content TEXT NOT NULL,
                source TEXT NOT NULL,
                evidence TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS world_entities_session ON world_entities(session_id, updated_at)")
        db.execute("CREATE INDEX IF NOT EXISTS world_relations_session ON world_relations(session_id, id)")
        db.execute("CREATE INDEX IF NOT EXISTS world_observations_session ON world_observations(session_id, id)")


def _json_properties(value: dict[str, Any]) -> str:
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError):
        raise HTTPException(422, "Свойства сущности должны быть корректным JSON.")
    if len(encoded) > 8000:
        raise HTTPException(413, "Свойства сущности превышают 8 КБ.")
    return encoded


def _entity_exists(db, session_id: str, entity_id: str) -> bool:
    return db.execute(
        "SELECT 1 FROM world_entities WHERE session_id = ? AND id = ?",
        (session_id, entity_id),
    ).fetchone() is not None


@router.get("/status", dependencies=[Depends(auth)])
def world_model_status():
    with connect() as db:
        counts = {}
        for table, key in (
            ("world_entities", "entities"),
            ("world_relations", "relations"),
            ("world_observations", "observations"),
        ):
            try:
                counts[key] = int(db.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"])
            except Exception:
                counts[key] = None
    return {
        "engine": "VERSAL PERSISTENT WORLD MODEL",
        "version": "1.0.0",
        "state": "available",
        "storage": "session_scoped",
        "counts": counts,
        "capabilities": ["entities", "directed_relations", "evidence_labels", "confidence_scores", "timestamped_observations"],
        "limitations": [
            "The graph stores explicit claims; it does not independently establish truth or causation.",
            "No continuously synchronized external-world simulator is included.",
            "Graph data is not automatically promoted into conversational memory.",
        ],
    }


@router.post("/entities", dependencies=[Depends(auth)])
def create_entity(body: EntityIn):
    entity_id = body.entity_id or uuid.uuid4().hex
    properties = _json_properties(body.properties)
    try:
        with connect() as db:
            db.execute(
                "INSERT INTO world_entities(id, session_id, name, entity_type, properties_json) VALUES (?, ?, ?, ?, ?)",
                (entity_id, body.session_id, body.name.strip(), body.entity_type.strip(), properties),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Сущность с таким идентификатором уже существует в этой сессии.")
    return {"created": True, "entity_id": entity_id, "session_id": body.session_id}


@router.get("/entities", dependencies=[Depends(auth)])
def list_entities(session_id: str = Query(min_length=1, max_length=128), limit: int = Query(default=100, ge=1, le=500)):
    with connect() as db:
        rows = db.execute(
            "SELECT id, name, entity_type, properties_json, created_at, updated_at "
            "FROM world_entities WHERE session_id = ? ORDER BY updated_at DESC, id LIMIT ?",
            (session_id, limit),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item["properties"] = json.loads(item.pop("properties_json"))
        except (TypeError, ValueError):
            item["properties"] = {}
            item.pop("properties_json", None)
        items.append(item)
    return {"items": items, "count": len(items), "session_id": session_id}


@router.post("/relations", dependencies=[Depends(auth)])
def create_relation(body: RelationIn):
    with connect() as db:
        if not _entity_exists(db, body.session_id, body.source_id) or not _entity_exists(db, body.session_id, body.target_id):
            raise HTTPException(404, "Обе сущности должны существовать в этой сессии.")
        try:
            cursor = db.execute(
                "INSERT INTO world_relations(session_id, source_id, target_id, relation_type, evidence, confidence) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (body.session_id, body.source_id, body.target_id, body.relation_type.strip(), body.evidence, body.confidence),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Такая связь уже существует в этой сессии.")
        relation_id = cursor.lastrowid
    return {"created": True, "relation_id": relation_id}


@router.get("/relations", dependencies=[Depends(auth)])
def list_relations(session_id: str = Query(min_length=1, max_length=128), limit: int = Query(default=200, ge=1, le=1000)):
    with connect() as db:
        rows = db.execute(
            "SELECT id, source_id, target_id, relation_type, evidence, confidence, created_at "
            "FROM world_relations WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows), "session_id": session_id}


@router.post("/observations", dependencies=[Depends(auth)])
def add_observation(body: ObservationIn):
    with connect() as db:
        if body.entity_id and not _entity_exists(db, body.session_id, body.entity_id):
            raise HTTPException(404, "Сущность не найдена в этой сессии.")
        cursor = db.execute(
            "INSERT INTO world_observations(session_id, entity_id, content, source, evidence) VALUES (?, ?, ?, ?, ?)",
            (body.session_id, body.entity_id, body.content.strip(), body.source.strip(), body.evidence),
        )
        observation_id = cursor.lastrowid
    return {"saved": True, "observation_id": observation_id}


@router.get("/observations", dependencies=[Depends(auth)])
def list_observations(session_id: str = Query(min_length=1, max_length=128), limit: int = Query(default=100, ge=1, le=500)):
    with connect() as db:
        rows = db.execute(
            "SELECT id, entity_id, content, source, evidence, created_at "
            "FROM world_observations WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows), "session_id": session_id}


# Relations are intentionally interpreted only as owner/model-declared links.
# The API never infers causation from timestamp proximity or text similarity.
_CAUSAL_RELATION_TYPES = {"causes", "caused_by", "triggers", "triggered_by", "precedes"}
_CONFLICT_RELATION_TYPES = {"contradicts", "conflicts_with", "supersedes"}


@router.get("/timeline", dependencies=[Depends(auth)])
def world_model_timeline(
    session_id: str = Query(min_length=1, max_length=128),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Return a bounded, chronological view of session episodes and declared links.

    Existing observations are retained as-is. Causal/conflict edges are exposed
    as declared claims with their evidence and confidence, never as verified truth.
    """
    with connect() as db:
        observations = db.execute(
            "SELECT id, entity_id, content, source, evidence, created_at "
            "FROM world_observations WHERE session_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        relations = db.execute(
            "SELECT id, source_id, target_id, relation_type, evidence, confidence, created_at "
            "FROM world_relations WHERE session_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        referenced_ids = {
            row["entity_id"] for row in observations if row["entity_id"]
        }
        for relation in relations:
            referenced_ids.add(relation["source_id"])
            referenced_ids.add(relation["target_id"])
        if referenced_ids:
            placeholders = ",".join("?" for _ in referenced_ids)
            entities = db.execute(
                "SELECT id, name, entity_type FROM world_entities "
                f"WHERE session_id = ? AND id IN ({placeholders})",
                (session_id, *referenced_ids),
            ).fetchall()
        else:
            entities = []

    entity_names = {row["id"]: row["name"] for row in entities}
    events = [{
        "event_id": f"observation:{row['id']}",
        "kind": "observation",
        "entity_id": row["entity_id"],
        "entity_name": entity_names.get(row["entity_id"]) if row["entity_id"] else None,
        "content": row["content"],
        "source": row["source"],
        "evidence": row["evidence"],
        "occurred_at": row["created_at"],
    } for row in observations]
    events.sort(key=lambda item: (str(item["occurred_at"] or ""), item["event_id"]), reverse=True)

    causal_links = []
    conflict_links = []
    for row in relations:
        relation_type = str(row["relation_type"] or "").casefold()
        link = {
            "relation_id": row["id"],
            "source_id": row["source_id"],
            "source_name": entity_names.get(row["source_id"]),
            "target_id": row["target_id"],
            "target_name": entity_names.get(row["target_id"]),
            "relation": row["relation_type"],
            "evidence": row["evidence"],
            "confidence": float(row["confidence"]),
            "declared_at": row["created_at"],
            "independently_verified": False,
        }
        if relation_type in _CAUSAL_RELATION_TYPES:
            causal_links.append(link)
        elif relation_type in _CONFLICT_RELATION_TYPES:
            conflict_links.append(link)

    return {
        "engine": "VERSAL EPISODIC TIMELINE",
        "version": "1.0.0",
        "session_id": session_id,
        "events": events[:limit],
        "causal_hypotheses": causal_links[:limit],
        "conflict_links": conflict_links[:limit],
        "counts": {
            "events": len(events),
            "causal_hypotheses": len(causal_links),
            "conflict_links": len(conflict_links),
        },
        "interpretation_policy": {
            "raw_observations_preserved": True,
            "causation_inferred_automatically": False,
            "conflicts_resolved_automatically": False,
            "links_are_verified_truth": False,
        },
    }
