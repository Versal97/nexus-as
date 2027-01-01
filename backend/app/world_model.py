"""Session-isolated persistent world model for VERSAL.

Stores explicit entities, directed relations and timestamped observations.
This is a structured knowledge graph, not a live physical-world simulator.
"""
from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timezone
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .session_authorization import account_session_auth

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

        db.execute("""
            CREATE TABLE IF NOT EXISTS world_causal_evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                relation_id INTEGER NOT NULL,
                outcome TEXT NOT NULL,
                study_design TEXT NOT NULL,
                evidence_summary TEXT NOT NULL,
                confounders_json TEXT NOT NULL DEFAULT '[]',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS world_causal_evaluations_session ON world_causal_evaluations(session_id, relation_id, id)")


        db.execute("""
            CREATE TABLE IF NOT EXISTS world_facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                fact_key TEXT NOT NULL, fact_value TEXT NOT NULL,
                valid_from TEXT NOT NULL, valid_to TEXT, source TEXT NOT NULL,
                evidence TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
                resolution_note TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS world_fact_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                fact_id INTEGER NOT NULL, action TEXT NOT NULL,
                snapshot_json TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS world_facts_session_key ON world_facts(session_id, fact_key, valid_from)")
        db.execute("CREATE INDEX IF NOT EXISTS world_fact_history_session ON world_fact_history(session_id, fact_id, id)")


def _json_properties(value: dict[str, Any]) -> str:
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError):
        raise HTTPException(422, "Свойства сущности должны быть корректным JSON.")
    if len(encoded) > 8000:
        raise HTTPException(413, "Свойства сущности превышают 8 КБ.")
    return encoded



def _safe_confidence(value: Any) -> float | None:
    """Decode persisted confidence without letting corrupt numeric data break reads."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        return None
    return result


def _entity_exists(db, session_id: str, entity_id: str) -> bool:
    return db.execute(
        "SELECT 1 FROM world_entities WHERE session_id = ? AND id = ?",
        (session_id, entity_id),
    ).fetchone() is not None


@router.get("/status", dependencies=[Depends(account_session_auth)])
def world_model_status(
    session_id: str = Query(min_length=1, max_length=128),
):
    with connect() as db:
        counts = {}
        for table, key in (
            ("world_entities", "entities"),
            ("world_relations", "relations"),
            ("world_observations", "observations"),
            ("world_facts", "temporal_facts"),
            ("world_fact_history", "fact_history_entries"),
        ):
            try:
                counts[key] = int(db.execute(
                    f"SELECT COUNT(*) AS n FROM {table} WHERE session_id = ?",
                    (session_id,),
                ).fetchone()["n"])
            except Exception:
                counts[key] = None
    return {
        "engine": "VERSAL PERSISTENT WORLD MODEL",
        "version": "1.0.0",
        "state": "available",
        "storage": "session_scoped",
        "session_id": session_id,
        "counts": counts,
        "capabilities": ["entities", "directed_relations", "evidence_labels", "confidence_scores", "timestamped_observations", "temporal_fact_intervals", "overlap_conflict_detection", "append_only_fact_history", "human_reviewed_resolution"],
        "limitations": [
            "The graph stores explicit claims; it does not independently establish truth or causation.",
            "No continuously synchronized external-world simulator is included.",
            "Graph data is not automatically promoted into conversational memory.",
            "Temporal fact conflicts are surfaced for human review and are never silently resolved.",
        ],
    }


@router.post("/entities", dependencies=[Depends(account_session_auth)])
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


@router.get("/entities", dependencies=[Depends(account_session_auth)])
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


@router.post("/relations", dependencies=[Depends(account_session_auth)])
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


@router.get("/relations", dependencies=[Depends(account_session_auth)])
def list_relations(session_id: str = Query(min_length=1, max_length=128), limit: int = Query(default=200, ge=1, le=1000)):
    with connect() as db:
        rows = db.execute(
            "SELECT id, source_id, target_id, relation_type, evidence, confidence, created_at "
            "FROM world_relations WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows), "session_id": session_id}


@router.post("/observations", dependencies=[Depends(account_session_auth)])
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


@router.get("/observations", dependencies=[Depends(account_session_auth)])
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


def world_model_integrity_audit(
    session_id: str = Query(min_length=1, max_length=128),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Run a bounded, read-only integrity audit over one session's World Model."""
    with connect() as db:
        broken_observations = db.execute(
            "SELECT o.id, o.entity_id FROM world_observations o "
            "LEFT JOIN world_entities e ON e.id = o.entity_id AND e.session_id = o.session_id "
            "WHERE o.session_id = ? AND o.entity_id IS NOT NULL AND e.id IS NULL "
            "ORDER BY o.id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        relation_rows = db.execute(
            "SELECT r.id, r.source_id, r.target_id, "
            "s.id AS source_found, t.id AS target_found "
            "FROM world_relations r "
            "LEFT JOIN world_entities s ON s.id = r.source_id AND s.session_id = r.session_id "
            "LEFT JOIN world_entities t ON t.id = r.target_id AND t.session_id = r.session_id "
            "WHERE r.session_id = ? AND (s.id IS NULL OR t.id IS NULL) "
            "ORDER BY r.id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        confidence_rows = db.execute(
            "SELECT id, confidence FROM world_relations "
            "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        orphan_evaluations = db.execute(
            "SELECT e.id, e.relation_id FROM world_causal_evaluations e "
            "LEFT JOIN world_relations r ON r.id = e.relation_id AND r.session_id = e.session_id "
            "WHERE e.session_id = ? AND r.id IS NULL ORDER BY e.id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        orphan_history = db.execute(
            "SELECT h.id, h.fact_id FROM world_fact_history h "
            "LEFT JOIN world_facts f ON f.id = h.fact_id AND f.session_id = h.session_id "
            "WHERE h.session_id = ? AND f.id IS NULL ORDER BY h.id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        malformed_entities = db.execute(
            "SELECT id, properties_json FROM world_entities "
            "WHERE session_id = ? ORDER BY updated_at DESC, id LIMIT ?",
            (session_id, limit),
        ).fetchall()
        malformed_evaluations = db.execute(
            "SELECT id, confounders_json FROM world_causal_evaluations "
            "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        facts = db.execute(
            "SELECT id, fact_key, fact_value, valid_from, valid_to, status "
            "FROM world_facts WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        # Count every source table independently of the finding queries. Without
        # these totals, a clean result could be reported even when the audit's
        # bounded result sets did not cover all records in the session.
        record_counts = {
            table: int(db.execute(
                f"SELECT COUNT(*) FROM {table} WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0])
            for table in (
                "world_entities",
                "world_relations",
                "world_observations",
                "world_causal_evaluations",
                "world_facts",
                "world_fact_history",
            )
        }

    def parse_time(value):
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except (ValueError, TypeError, AttributeError):
            return None

    malformed_relation_confidence = [
        int(row["id"]) for row in confidence_rows
        if _safe_confidence(row["confidence"]) is None
    ]

    malformed_entity_properties = []
    for row in malformed_entities:
        try:
            properties = json.loads(row["properties_json"])
            if not isinstance(properties, dict):
                malformed_entity_properties.append(str(row["id"]))
        except (TypeError, ValueError):
            malformed_entity_properties.append(str(row["id"]))

    malformed_causal_confounders = []
    for row in malformed_evaluations:
        try:
            confounders = json.loads(row["confounders_json"])
            if not isinstance(confounders, list) or any(
                not isinstance(item, str) for item in confounders
            ):
                malformed_causal_confounders.append(int(row["id"]))
        except (TypeError, ValueError):
            malformed_causal_confounders.append(int(row["id"]))

    invalid_intervals = []
    malformed_times = []
    for fact in facts:
        start = parse_time(fact["valid_from"])
        end = parse_time(fact["valid_to"])
        if start is None or (fact["valid_to"] is not None and end is None):
            malformed_times.append(int(fact["id"]))
        elif end is not None and end <= start:
            invalid_intervals.append(int(fact["id"]))

    conflicting_pairs = []
    eligible = []
    for row in facts:
        if row["status"] not in {"active", "conflict", "confirmed"}:
            continue
        start, end = parse_time(row["valid_from"]), parse_time(row["valid_to"])
        if start is None or (row["valid_to"] is not None and end is None):
            continue
        if end is not None and end <= start:
            continue
        eligible.append(row)
    for index, left in enumerate(eligible):
        left_start, left_end = parse_time(left["valid_from"]), parse_time(left["valid_to"])
        for right in eligible[index + 1:]:
            if str(left["fact_key"]).casefold() != str(right["fact_key"]).casefold():
                continue
            if str(left["fact_value"]).casefold() == str(right["fact_value"]).casefold():
                continue
            right_start, right_end = parse_time(right["valid_from"]), parse_time(right["valid_to"])
            if right_start is None:
                continue
            if (right_end is None or left_start < right_end) and (left_end is None or right_start < left_end):
                conflicting_pairs.append({
                    "fact_ids": [int(left["id"]), int(right["id"])],
                    "fact_key": left["fact_key"],
                    "statuses": [left["status"], right["status"]],
                })
                if len(conflicting_pairs) >= limit:
                    break
        if len(conflicting_pairs) >= limit:
            break

    categories = {
        "observations_with_missing_or_foreign_entities": [
            {"observation_id": int(row["id"]), "entity_id": row["entity_id"]}
            for row in broken_observations
        ],
        "relations_with_missing_or_foreign_entities": [
            {"relation_id": int(row["id"]), "source_missing": row["source_found"] is None,
             "target_missing": row["target_found"] is None}
            for row in relation_rows
        ],
        "causal_evaluations_with_missing_relations": [
            {"evaluation_id": int(row["id"]), "relation_id": int(row["relation_id"])}
            for row in orphan_evaluations
        ],
        "fact_history_with_missing_facts": [
            {"history_id": int(row["id"]), "fact_id": int(row["fact_id"])}
            for row in orphan_history
        ],
        "relations_with_malformed_confidence": malformed_relation_confidence,
        "entities_with_malformed_properties": malformed_entity_properties,
        "causal_evaluations_with_malformed_confounders": malformed_causal_confounders,
        "invalid_fact_intervals": invalid_intervals,
        "malformed_fact_timestamps": malformed_times,
        "overlapping_conflicting_facts": conflicting_pairs,
    }
    issue_count = sum(len(items) for items in categories.values())
    source_records_within_limit = all(count <= limit for count in record_counts.values())
    conflict_results_within_limit = len(conflicting_pairs) < limit
    complete_within_limit = source_records_within_limit and conflict_results_within_limit
    status = "issues_found" if issue_count else (
        "no_issues_detected" if complete_within_limit else "incomplete_scan"
    )
    return {
        "engine": "VERSAL WORLD MODEL INTEGRITY AUDIT",
        "version": "1.0.0",
        "session_id": session_id,
        "read_only": True,
        "complete_within_limit": complete_within_limit,
        "fact_records_scanned": len(facts),
        "fact_scan_limit": limit,
        "record_counts": record_counts,
        "record_scan_limit": limit,
        "issue_count": issue_count,
        "status": status,
        "issues": categories,
        "policy": {
            "automatic_repairs_performed": False,
            "cross_session_records_disclosed": False,
            "absence_of_detected_issues_proves_truth": False,
        },
    }


@router.get("/integrity-audit", dependencies=[Depends(account_session_auth)])
def world_model_integrity_audit_endpoint(
    session_id: str = Query(min_length=1, max_length=128),
    limit: int = Query(default=100, ge=1, le=500),
):
    return world_model_integrity_audit(session_id=session_id, limit=limit)

@router.get("/timeline", dependencies=[Depends(account_session_auth)])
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
        temporal_facts = db.execute(
            "SELECT id, fact_key, fact_value, valid_from, valid_to, source, evidence, "
            "status, resolution_note, created_at, updated_at "
            "FROM world_facts WHERE session_id = ? "
            "ORDER BY valid_from DESC, id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        fact_history = db.execute(
            "SELECT id, fact_id, action, snapshot_json, created_at "
            "FROM world_fact_history WHERE session_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (session_id, min(limit * 3, 1000)),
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
            "confidence": _safe_confidence(row["confidence"]),
            "confidence_data_warning": _safe_confidence(row["confidence"]) is None,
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
        "temporal_facts": [dict(row) for row in temporal_facts],
        "fact_history": [dict(row) for row in fact_history],
        "counts": {
            "events": len(events),
            "causal_hypotheses": len(causal_links),
            "conflict_links": len(conflict_links),
            "temporal_facts": len(temporal_facts),
            "fact_history": len(fact_history),
            "temporal_fact_conflicts": sum(row["status"] == "conflict" for row in temporal_facts),
        },
        "interpretation_policy": {
            "raw_observations_preserved": True,
            "causation_inferred_automatically": False,
            "conflicts_resolved_automatically": False,
            "links_are_verified_truth": False,
            "temporal_facts_are_verified_truth": False,
            "fact_history_is_append_only_audit_context": True,
        },
    }



class CausalEvaluationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    outcome: str = Field(pattern="^(supported|contradicted|inconclusive)$")
    study_design: str = Field(default="observational", pattern="^(observational|interventional|natural_experiment|simulation)$")
    evidence_summary: str = Field(min_length=3, max_length=4000)
    confounders_considered: list[str] = Field(default_factory=list, max_length=20)


@router.post("/causal-hypotheses/{relation_id}/evaluations", dependencies=[Depends(account_session_auth)])
def evaluate_causal_hypothesis(relation_id: int, body: CausalEvaluationIn):
    """Append a human/model-entered assessment; never convert it into verified causation."""
    evidence_summary = body.evidence_summary.strip()
    if len(evidence_summary) < 3:
        raise HTTPException(422, "Описание доказательств не должно быть пустым.")
    confounders = [item.strip()[:240] for item in body.confounders_considered if item.strip()]
    if len(confounders) != len(body.confounders_considered):
        raise HTTPException(422, "Список возможных смешивающих факторов содержит пустые значения.")
    with connect() as db:
        relation = db.execute(
            "SELECT relation_type FROM world_relations WHERE session_id = ? AND id = ?",
            (body.session_id, relation_id),
        ).fetchone()
        if not relation:
            raise HTTPException(404, "Причинная гипотеза не найдена в этой сессии.")
        if str(relation["relation_type"] or "").casefold() not in _CAUSAL_RELATION_TYPES:
            raise HTTPException(422, "Оценивать можно только связь, обозначенную как причинная гипотеза.")
        cursor = db.execute(
            "INSERT INTO world_causal_evaluations(session_id, relation_id, outcome, study_design, evidence_summary, confounders_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (body.session_id, relation_id, body.outcome, body.study_design,
             evidence_summary, json.dumps(confounders, ensure_ascii=False)),
        )
        evaluation_id = cursor.lastrowid
    return {
        "saved": True,
        "evaluation_id": evaluation_id,
        "relation_id": relation_id,
        "outcome": body.outcome,
        "append_only": True,
        "causation_verified": False,
        "session_id": body.session_id,
    }


@router.get("/causal-hypotheses/{relation_id}/evaluations", dependencies=[Depends(account_session_auth)])
def list_causal_hypothesis_evaluations(
    relation_id: int,
    session_id: str = Query(min_length=1, max_length=128),
    limit: int = Query(default=100, ge=1, le=500),
):
    with connect() as db:
        relation = db.execute(
            "SELECT id FROM world_relations WHERE session_id = ? AND id = ?",
            (session_id, relation_id),
        ).fetchone()
        if not relation:
            raise HTTPException(404, "Причинная гипотеза не найдена в этой сессии.")
        rows = db.execute(
            "SELECT id, outcome, study_design, evidence_summary, confounders_json, created_at "
            "FROM world_causal_evaluations WHERE session_id = ? AND relation_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (session_id, relation_id, limit),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        try:
            item["confounders_considered"] = json.loads(item.pop("confounders_json"))
        except (TypeError, ValueError):
            item["confounders_considered"] = []
            item.pop("confounders_json", None)
        item["causation_verified"] = False
        items.append(item)
    return {
        "items": items,
        "count": len(items),
        "session_id": session_id,
        "relation_id": relation_id,
        "interpretation": "Assessments are recorded evidence reviews, not proof of causation.",
    }



class TemporalFactIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    fact_key: str = Field(min_length=1, max_length=160)
    fact_value: str = Field(min_length=1, max_length=2000)
    valid_from: str | None = Field(default=None, max_length=40)
    valid_to: str | None = Field(default=None, max_length=40)
    source: str = Field(default="user", min_length=1, max_length=120)
    evidence: str = Field(default="observed", pattern="^(observed|source_supported|hypothesis|assumption)$")


class TemporalFactResolutionIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    status: str = Field(pattern="^(confirmed|rejected|superseded)$")
    note: str = Field(min_length=3, max_length=1000)


def _normalize_fact_time(value: str | None, default_now: bool = False) -> str | None:
    if value is None:
        return datetime.now(timezone.utc).isoformat(timespec="seconds") if default_now else None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(422, "Дата должна быть ISO 8601, например 2026-12-17T10:30:00Z.")


def _fact_history(db, session_id: str, fact_id: int, action: str, row) -> None:
    snapshot = {key: row[key] for key in row.keys()}
    db.execute(
        "INSERT INTO world_fact_history(session_id, fact_id, action, snapshot_json) VALUES (?, ?, ?, ?)",
        (session_id, fact_id, action, json.dumps(snapshot, ensure_ascii=False, default=str)),
    )


@router.post("/facts", dependencies=[Depends(account_session_auth)])
def add_temporal_fact(body: TemporalFactIn):
    fact_key, fact_value = body.fact_key.strip().casefold(), body.fact_value.strip()
    if not fact_key or not fact_value:
        raise HTTPException(422, "Ключ и значение факта не должны быть пустыми.")
    valid_from = _normalize_fact_time(body.valid_from, default_now=True)
    valid_to = _normalize_fact_time(body.valid_to)
    if valid_to and valid_to <= valid_from:
        raise HTTPException(422, "Дата окончания должна быть позже даты начала.")
    with connect() as db:
        duplicate = db.execute(
            "SELECT id, status FROM world_facts WHERE session_id = ? AND fact_key = ? "
            "AND lower(fact_value) = lower(?) AND status IN ('active', 'conflict', 'confirmed') "
            "AND (valid_to IS NULL OR valid_to > ?) AND (? IS NULL OR valid_from < ?) "
            "ORDER BY id DESC LIMIT 1",
            (body.session_id, fact_key, fact_value, valid_from, valid_to, valid_to),
        ).fetchone()
        if duplicate:
            return {
                "created": False, "duplicate": True, "fact_id": int(duplicate["id"]),
                "status": duplicate["status"], "conflicts_with": [],
                "requires_human_review": duplicate["status"] == "conflict",
                "session_id": body.session_id,
            }
        overlaps = db.execute(
            "SELECT * FROM world_facts WHERE session_id = ? AND fact_key = ? "
            "AND status IN ('active', 'conflict', 'confirmed') AND (valid_to IS NULL OR valid_to > ?) "
            "AND (? IS NULL OR valid_from < ?)",
            (body.session_id, fact_key, valid_from, valid_to, valid_to),
        ).fetchall()
        conflicts = [row for row in overlaps if row["fact_value"].casefold() != fact_value.casefold()]
        cursor = db.execute(
            "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (body.session_id, fact_key, fact_value, valid_from, valid_to,
             body.source.strip(), body.evidence, "conflict" if conflicts else "active"),
        )
        fact_id = cursor.lastrowid
        for row in conflicts:
            if row["status"] == "active":
                db.execute(
                    "UPDATE world_facts SET status = 'conflict', updated_at = CURRENT_TIMESTAMP "
                    "WHERE session_id = ? AND id = ?", (body.session_id, row["id"]),
                )
                refreshed = db.execute(
                    "SELECT * FROM world_facts WHERE session_id = ? AND id = ?",
                    (body.session_id, row["id"]),
                ).fetchone()
                _fact_history(db, body.session_id, row["id"], "marked_conflict", refreshed)
        created = db.execute(
            "SELECT * FROM world_facts WHERE session_id = ? AND id = ?",
            (body.session_id, fact_id),
        ).fetchone()
        _fact_history(db, body.session_id, fact_id, "created", created)
    return {
        "created": True, "fact_id": fact_id,
        "status": "conflict" if conflicts else "active",
        "conflicts_with": [int(row["id"]) for row in conflicts],
        "requires_human_review": bool(conflicts), "session_id": body.session_id,
    }


@router.get("/facts", dependencies=[Depends(account_session_auth)])
def list_temporal_facts(
    session_id: str = Query(min_length=1, max_length=128),
    limit: int = 100,
    include_history: bool = False,
):
    if not 1 <= limit <= 500:
        raise HTTPException(422, "Лимит должен быть от 1 до 500.")
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM world_facts WHERE session_id = ? ORDER BY valid_from DESC, id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        history = db.execute(
            "SELECT id, fact_id, action, snapshot_json, created_at FROM world_fact_history "
            "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, min(limit * 3, 1000)),
        ).fetchall() if include_history else []
    return {
        "items": [dict(row) for row in rows], "history": [dict(row) for row in history],
        "count": len(rows), "conflict_count": sum(row["status"] == "conflict" for row in rows),
        "session_id": session_id,
        "policy": {"conflicts_are_auto_resolved": False, "original_records_are_preserved": True,
                   "time_intervals_are_utc": True},
    }


@router.post("/facts/{fact_id}/resolve", dependencies=[Depends(account_session_auth)])
def resolve_temporal_fact(fact_id: int, body: TemporalFactResolutionIn):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM world_facts WHERE session_id = ? AND id = ?",
            (body.session_id, fact_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Запись факта не найдена в этой сессии.")
        if row["status"] in {"rejected", "superseded"}:
            raise HTTPException(409, "Эта запись уже закрыта; история не перезаписывается.")
        if body.status == "confirmed":
            confirmed_conflicts = db.execute(
                "SELECT id FROM world_facts WHERE session_id = ? AND fact_key = ? "
                "AND id != ? AND status = 'confirmed' AND lower(fact_value) != lower(?) "
                "AND (valid_to IS NULL OR valid_to > ?) "
                "AND (? IS NULL OR valid_from < ?)",
                (body.session_id, row["fact_key"], fact_id, row["fact_value"],
                 row["valid_from"], row["valid_to"], row["valid_to"]),
            ).fetchall()
            if confirmed_conflicts:
                conflict_ids = [int(item["id"]) for item in confirmed_conflicts]
                raise HTTPException(
                    409,
                    "Нельзя подтвердить противоречащий факт, пока не разрешены уже подтверждённые записи: "
                    + ", ".join(str(item) for item in conflict_ids)
                    + ". Сначала явно пометьте прежнюю запись как superseded или rejected.",
                )
        db.execute(
            "UPDATE world_facts SET status = ?, resolution_note = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE session_id = ? AND id = ?",
            (body.status, body.note.strip(), body.session_id, fact_id),
        )
        updated = db.execute(
            "SELECT * FROM world_facts WHERE session_id = ? AND id = ?",
            (body.session_id, fact_id),
        ).fetchone()
        _fact_history(db, body.session_id, fact_id, "human_" + body.status, updated)
        if body.status == "confirmed":
            competitors = db.execute(
                "SELECT * FROM world_facts WHERE session_id = ? AND fact_key = ? AND id != ? "
                "AND status = 'conflict' AND fact_value != ? "
                "AND (valid_to IS NULL OR valid_to > ?) "
                "AND (? IS NULL OR valid_from < ?)",
                (body.session_id, row["fact_key"], fact_id, row["fact_value"],
                 row["valid_from"], row["valid_to"], row["valid_to"]),
            ).fetchall()
            for competitor in competitors:
                note = "Заменено после подтверждения факта #" + str(fact_id) + ": " + body.note.strip()
                db.execute(
                    "UPDATE world_facts SET status = 'superseded', resolution_note = ?, "
                    "updated_at = CURRENT_TIMESTAMP WHERE session_id = ? AND id = ?",
                    (note[:1000], body.session_id, competitor["id"]),
                )
                superseded = db.execute(
                    "SELECT * FROM world_facts WHERE session_id = ? AND id = ?",
                    (body.session_id, competitor["id"]),
                ).fetchone()
                _fact_history(db, body.session_id, competitor["id"], "human_superseded_by_confirmation", superseded)
    return {"resolved": True, "fact_id": fact_id, "status": body.status, "history_preserved": True}


class ScenarioTransitionIn(BaseModel):
    transition_id: str = Field(min_length=1, max_length=64)
    conditions: dict[str, Any] = Field(default_factory=dict)
    set_values: dict[str, Any] = Field(default_factory=dict)
    add_values: dict[str, Any] = Field(default_factory=dict)
    note: str = Field(default="", max_length=400)


class ScenarioProjectionIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    initial_state: dict[str, Any] = Field(min_length=1, max_length=50)
    transitions: list[ScenarioTransitionIn] = Field(min_length=1, max_length=20)


def _scenario_scalar(value: Any, label: str):
    if value is None or isinstance(value, (str, bool, int)):
        if isinstance(value, str) and len(value) > 256:
            raise HTTPException(422, f"{label}: строковое значение превышает 256 символов.")
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise HTTPException(422, f"{label}: допускаются только конечные числа, строки, bool или null.")


def _scenario_mapping(values: dict[str, Any], label: str) -> dict[str, Any]:
    if len(values) > 50:
        raise HTTPException(422, f"{label}: превышен лимит 50 полей.")
    normalized = {}
    for key, value in values.items():
        if not isinstance(key, str) or not key.strip() or len(key.strip()) > 64:
            raise HTTPException(422, f"{label}: ключ должен содержать от 1 до 64 символов.")
        clean_key = key.strip()
        if clean_key in normalized:
            raise HTTPException(422, f"{label}: повторяющийся ключ после нормализации.")
        normalized[clean_key] = _scenario_scalar(value, label + "." + clean_key)
    return normalized


def world_model_scenario_projection(body: ScenarioProjectionIn) -> dict:
    """Apply explicit caller-supplied state transitions without learning or persisting them."""
    state = _scenario_mapping(body.initial_state, "initial_state")
    if not state:
        raise HTTPException(422, "initial_state не должен быть пустым.")

    seen_ids = set()
    normalized_steps = []
    for step in body.transitions:
        transition_id = step.transition_id.strip()
        if not transition_id or transition_id in seen_ids:
            raise HTTPException(422, "Идентификаторы переходов должны быть непустыми и уникальными.")
        seen_ids.add(transition_id)
        conditions = _scenario_mapping(step.conditions, "conditions")
        set_values = _scenario_mapping(step.set_values, "set_values")
        if len(step.add_values) > 50:
            raise HTTPException(422, "add_values: превышен лимит 50 полей.")
        add_values = {}
        for key, delta in step.add_values.items():
            if not isinstance(key, str) or not key.strip() or len(key.strip()) > 64:
                raise HTTPException(422, "add_values: ключ должен содержать от 1 до 64 символов.")
            clean_key = key.strip()
            if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not math.isfinite(float(delta)):
                raise HTTPException(422, "add_values: приращения должны быть конечными числами.")
            if clean_key in add_values:
                raise HTTPException(422, "add_values: повторяющийся ключ после нормализации.")
            add_values[clean_key] = float(delta)
        normalized_steps.append((transition_id, conditions, set_values, add_values, step.note.strip()))

    trace = []
    applied = 0
    skipped = 0
    for transition_id, conditions, set_values, add_values, note in normalized_steps:
        before = dict(state)
        conditions_met = all(key in state and state[key] == expected for key, expected in conditions.items())
        if not conditions_met:
            skipped += 1
            trace.append({
                "transition_id": transition_id,
                "status": "skipped_condition_not_met",
                "conditions_met": False,
                "before": before,
                "after": dict(state),
                "note": note,
            })
            continue

        if len(set(state) | set(set_values)) > 50:
            raise HTTPException(422, "Переход превысит лимит 50 полей состояния.")
        next_state = dict(state)
        next_state.update(set_values)
        for key, delta in add_values.items():
            current = next_state.get(key)
            if isinstance(current, bool) or not isinstance(current, (int, float)):
                raise HTTPException(422, f"add_values.{key}: текущее значение должно быть числом.")
            updated = float(current) + delta
            if not math.isfinite(updated):
                raise HTTPException(422, f"add_values.{key}: результат вышел за конечный диапазон.")
            next_state[key] = updated
        state = next_state
        applied += 1
        trace.append({
            "transition_id": transition_id,
            "status": "applied",
            "conditions_met": True,
            "before": before,
            "after": dict(state),
            "note": note,
        })

    return {
        "engine": "VERSAL WORLD MODEL SCENARIO PROJECTION",
        "version": "1.0.0",
        "session_id": body.session_id,
        "mode": "deterministic_explicit_rule_projection",
        "read_only": True,
        "initial_state": _scenario_mapping(body.initial_state, "initial_state"),
        "final_state": state,
        "trace": trace,
        "counts": {
            "transitions_requested": len(normalized_steps),
            "transitions_applied": applied,
            "transitions_skipped": skipped,
        },
        "policy": {
            "database_reads": 0,
            "database_writes": 0,
            "external_calls": 0,
            "automatic_fact_mutations": False,
            "causality_verified": False,
            "future_state_is_guaranteed": False,
            "results_are_conditional_on_supplied_rules": True,
        },
        "limitations": [
            "The projection applies only caller-supplied deterministic conditions and updates.",
            "It does not learn transition rules, infer causality, or claim to be a verified digital twin.",
            "It does not write simulated states back into persistent World Model facts.",
        ],
    }


@router.post("/scenarios/project", dependencies=[Depends(account_session_auth)])
def world_model_scenario_projection_endpoint(body: ScenarioProjectionIn):
    return world_model_scenario_projection(body)
