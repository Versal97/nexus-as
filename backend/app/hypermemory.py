"""VERSAL HyperMemory v1: explainable, session-scoped memory retrieval."""
from __future__ import annotations
import json, math, re, uuid
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from .db import connect
from .security import auth
from .session_authorization import account_session_auth

router = APIRouter(prefix="/v1/hypermemory", tags=["hypermemory"])
_MEMORY_RETRIEVAL_MAX_SCAN = 5000
_WORDS = re.compile(r"[a-zа-яё0-9]{2,}", re.IGNORECASE)
_STOP = {"это", "как", "что", "для", "или", "при", "над", "под", "про", "мне", "меня", "тебя", "the", "and", "for", "with", "from", "that", "this"}
_TYPES = ("fact", "preference", "goal", "project", "decision", "experience")

class HyperMemoryIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=4000)
    memory_type: Literal["fact", "preference", "goal", "project", "decision", "experience"] = "fact"
    tags: list[str] = Field(default_factory=list, max_length=12)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    importance: int = Field(default=3, ge=1, le=5)
    source: Literal["user_confirmed", "user_supplied", "approved_research", "inferred"] = "user_supplied"

class HyperMemorySearchIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=12, ge=1, le=30)
    max_chars: int = Field(default=7000, ge=100, le=12000)

def init_hypermemory_db():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS hypermemory_records (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL, content TEXT NOT NULL,
            memory_type TEXT NOT NULL, tags_json TEXT NOT NULL, confidence REAL NOT NULL,
            importance INTEGER NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
            access_count INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, last_accessed_at TEXT)""")
        db.execute("CREATE INDEX IF NOT EXISTS hypermemory_session_status ON hypermemory_records(session_id, status, created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS hypermemory_session_status_created_id ON hypermemory_records(session_id, status, created_at DESC, id DESC)")

def _tokens(value):
    return {w.casefold() for w in _WORDS.findall(value or "") if w.casefold() not in _STOP}

def _decode(row):
    """Decode persisted memory defensively; database rows are not trusted input."""
    item = dict(row)
    raw_tags = item.pop("tags_json", None)
    try:
        tags = json.loads(raw_tags) if isinstance(raw_tags, str) else []
    except (TypeError, ValueError):
        tags = []
    if not isinstance(tags, list):
        tags = []
    item["tags"] = [tag.strip().casefold()[:40] for tag in tags if isinstance(tag, str) and tag.strip()][:12]

    content = item.get("content")
    item["content"] = content[:4000] if isinstance(content, str) else ""
    try:
        importance = int(item.get("importance", 1))
    except (TypeError, ValueError, OverflowError):
        importance = 1
    item["importance"] = max(1, min(5, importance))
    try:
        confidence = float(item.get("confidence", 0.0))
        if not math.isfinite(confidence):
            confidence = 0.0
    except (TypeError, ValueError, OverflowError):
        confidence = 0.0
    item["confidence"] = max(0.0, min(1.0, confidence))
    for key in ("id", "memory_type", "source", "created_at"):
        value = item.get(key)
        item[key] = str(value)[:128] if value is not None else ""
    return item

def store_memory(body: HyperMemoryIn):
    content = body.content.strip()
    if not content: raise HTTPException(422, "Содержимое памяти не должно быть пустым.")
    tags = list(dict.fromkeys(t.strip().casefold()[:40] for t in body.tags if t.strip()))
    record_id, created = str(uuid.uuid4()), datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute("INSERT INTO hypermemory_records (id,session_id,content,memory_type,tags_json,confidence,importance,source,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                   (record_id, body.session_id, content, body.memory_type, json.dumps(tags, ensure_ascii=False), body.confidence, body.importance, body.source, created))
    return {"id": record_id, "saved": True, "session_id": body.session_id, "memory_type": body.memory_type}

def retrieve_memories(body: HyperMemorySearchIn, *, record_access: bool = True,
                     max_scan: int = _MEMORY_RETRIEVAL_MAX_SCAN):
    query_tokens, query = _tokens(body.query), body.query.strip().casefold()
    ranked, now = [], datetime.now(timezone.utc)
    cursor = None
    scanned = 0
    try:
        max_scan = max(1, min(int(max_scan), 50000))
    except (TypeError, ValueError, OverflowError):
        max_scan = _MEMORY_RETRIEVAL_MAX_SCAN
    with connect() as db:
        available = int(db.execute(
            "SELECT COUNT(*) AS n FROM hypermemory_records WHERE session_id=? AND status='active'",
            (body.session_id,),
        ).fetchone()["n"])
        while scanned < max_scan:
            page_size = min(500, max_scan - scanned)
            if cursor is None:
                rows = db.execute(
                    "SELECT id,content,memory_type,tags_json,confidence,importance,source,"
                    "access_count,created_at,last_accessed_at FROM hypermemory_records "
                    "WHERE session_id=? AND status='active' "
                    "ORDER BY created_at DESC,id DESC LIMIT ?",
                    (body.session_id, page_size),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT id,content,memory_type,tags_json,confidence,importance,source,"
                    "access_count,created_at,last_accessed_at FROM hypermemory_records "
                    "WHERE session_id=? AND status='active' "
                    "AND (created_at < ? OR (created_at = ? AND id < ?)) "
                    "ORDER BY created_at DESC,id DESC LIMIT ?",
                    (body.session_id, cursor[0], cursor[0], cursor[1], page_size),
                ).fetchall()
            if not rows:
                break
            scanned += len(rows)
            for row in rows:
                item = _decode(row)
                overlap = len(query_tokens & _tokens(item["content"]))
                tag_overlap = len(query_tokens & set(item["tags"]))
                phrase = 2.0 if query and query in item["content"].casefold() else 0.0
                try:
                    recency = 1.0 / (
                        1.0 + max(0.0, (now-datetime.fromisoformat(item["created_at"])).total_seconds()/86400) / 30.0
                    )
                except (TypeError, ValueError, OverflowError, OSError):
                    recency = 0.0
                score = overlap*3.0 + tag_overlap*2.0 + phrase + item["importance"]*0.25 + item["confidence"]*0.5 + recency
                if not query_tokens or overlap or tag_overlap or phrase:
                    ranked.append((score,item))
            last = rows[-1]
            cursor = (last["created_at"], last["id"])
            if len(rows) < page_size:
                break

        ranked.sort(key=lambda pair: (-pair[0], pair[1]["created_at"], pair[1]["id"]))
        selected, used = [], 0
        for score, item in ranked:
            cost=len(item["content"])+24
            if len(selected)>=body.limit: break
            if used+cost>body.max_chars: continue
            item["relevance_score"]=round(score,3); selected.append(item); used+=cost
        if selected and record_access:
            at=now.isoformat()
            try:
                db.executemany(
                    "UPDATE hypermemory_records SET access_count=access_count+1,last_accessed_at=? "
                    "WHERE id=? AND session_id=? AND status='active'",
                    [(at,item["id"],body.session_id) for item in selected],
                )
            except Exception:
                # Access analytics are best-effort; do not discard valid retrieved memories.
                pass
    return {"items":selected,"count":len(selected),"query":body.query,
            "method":"lexical_tags_importance_confidence_recency",
            "scope":"single_session","model_trained":False,
            "retrieval_coverage": {
                "scanned": scanned, "available": available,
                "complete": scanned >= available, "max_scan": max_scan,
                "query_succeeded": True,
            },
            "limitations":[
                "Keyword/tag retrieval is not embedding-based semantic search.",
                "Stored records are not automatically fact-checked.",
                "A partial retrieval scan may omit older relevant memories.",
            ]}

def retrieve_memories_across_sessions(session_ids: list[str], query: str, limit: int = 12,
                                         max_chars: int = 7000,
                                         max_scan: int = _MEMORY_RETRIEVAL_MAX_SCAN):
    """Retrieve from explicit authorized session scopes with per-scope coverage."""
    selected_sessions = list(dict.fromkeys(
        value for value in session_ids if isinstance(value, str) and value.strip()
    ))
    combined, seen, item_sessions, coverage_by_session = [], set(), {}, []
    for session_id in selected_sessions:
        result = retrieve_memories(
            HyperMemorySearchIn(session_id=session_id, query=query, limit=limit, max_chars=max_chars),
            record_access=False, max_scan=max_scan,
        )
        coverage_by_session.append({"session_scope": session_id, **result["retrieval_coverage"]})
        for item in result["items"]:
            if item["id"] not in seen:
                seen.add(item["id"])
                combined.append(item)
                item_sessions[item["id"]] = session_id
    combined.sort(key=lambda item: (-float(item.get("relevance_score", 0.0)),
                                    str(item.get("created_at", "")), str(item.get("id", ""))))
    output, used = [], 0
    for item in combined:
        cost = len(item["content"]) + 24
        if len(output) >= limit:
            break
        if used + cost > max_chars:
            continue
        output.append(item)
        used += cost
    if output:
        accessed_at = datetime.now(timezone.utc).isoformat()
        try:
            with connect() as db:
                db.executemany(
                    "UPDATE hypermemory_records SET access_count=access_count+1,last_accessed_at=? "
                    "WHERE id=? AND session_id=? AND status='active'",
                    [(accessed_at, item["id"], item_sessions[item["id"]]) for item in output],
                )
        except Exception:
            # Search results remain useful if access analytics cannot be persisted.
            pass
    return {
        "items": output, "count": len(output), "query": query,
        "method": "merged_lexical_tags_importance_confidence_recency",
        "scope": "explicit_authorized_sessions", "model_trained": False,
        "retrieval_coverage": {
            "sessions": coverage_by_session,
            "scanned": sum(item["scanned"] for item in coverage_by_session),
            "available": (sum(item["available"] for item in coverage_by_session)
                          if all(item["available"] is not None for item in coverage_by_session) else None),
            "complete": all(item["complete"] for item in coverage_by_session),
            "query_succeeded": all(item["query_succeeded"] for item in coverage_by_session),
        },
        "limitations": [
            "Retrieval is lexical and tag-based, not embedding-based semantic search.",
            "Only explicitly supplied session scopes are searched.",
            "Stored facts are not automatically verified.",
            "A partial retrieval scan may omit older relevant memories.",
        ],
    }


@router.post("/records", dependencies=[Depends(account_session_auth)])
def create_hypermemory_record(body: HyperMemoryIn): return store_memory(body)

@router.post("/retrieve", dependencies=[Depends(account_session_auth)])
def search_hypermemory(body: HyperMemorySearchIn): return retrieve_memories(body)

@router.get("/status", dependencies=[Depends(account_session_auth)])
def hypermemory_status(session_id: str=Query(default="default",min_length=1,max_length=128)):
    with connect() as db:
        row=db.execute("SELECT COUNT(*) AS total,SUM(CASE WHEN status='active' THEN 1 ELSE 0 END) AS active,SUM(access_count) AS accesses FROM hypermemory_records WHERE session_id=?",(session_id,)).fetchone()
    return {"engine":"VERSAL HYPERMEMORY","version":"1.0.0","state":"ready","records_total":row["total"] or 0,
            "records_active":row["active"] or 0,"retrieval_accesses":row["accesses"] or 0,"memory_types":list(_TYPES),
            "isolation":"session_scoped","semantic_embeddings":False,"autonomous_fact_creation":False}

@router.delete("/records/{record_id}", dependencies=[Depends(account_session_auth)])
def archive_hypermemory_record(record_id: str,session_id: str=Query(min_length=1,max_length=128)):
    with connect() as db:
        result=db.execute("UPDATE hypermemory_records SET status='archived' WHERE id=? AND session_id=? AND status='active'",(record_id,session_id))
        if result.rowcount==0: raise HTTPException(404,"Запись памяти не найдена.")
    return {"archived":True,"id":record_id}


def build_retrieval_coverage_notice(result: Any) -> str:
    """Explain incomplete memory retrieval to the answer model without exposing scope IDs."""
    if not isinstance(result, dict):
        return ""
    coverage = result.get("retrieval_coverage")
    if not isinstance(coverage, dict) or coverage.get("complete") is True:
        return ""
    sessions = coverage.get("sessions")
    if not isinstance(sessions, list):
        sessions = [coverage]
    scanned = available = 0
    has_counts = False
    query_failed = coverage.get("query_succeeded") is False
    for item in sessions:
        if not isinstance(item, dict):
            continue
        if item.get("query_succeeded") is False:
            query_failed = True
        try:
            current_scanned = int(item.get("scanned", item.get("scanned_records", 0)))
            current_available = item.get("available", item.get("available_records"))
            if current_available is not None and current_scanned >= 0 and int(current_available) >= 0:
                scanned += current_scanned
                available += int(current_available)
                has_counts = True
        except (TypeError, ValueError, OverflowError):
            continue
    if query_failed:
        return (
            "ОГРАНИЧЕНИЕ ПОСТОЯННОЙ ПАМЯТИ: поиск памяти завершился с ошибкой "
            "или не смог проверить все записи. Отсутствие найденного воспоминания "
            "не означает, что такой записи нет. Не выдумывай её содержимое; "
            "обозначь неопределённость и при необходимости уточни у пользователя."
        )
    counts = f" Просмотрено записей: {scanned} из {available}." if has_counts else ""
    return (
        "ОГРАНИЧЕНИЕ ПОСТОЯННОЙ ПАМЯТИ: поиск был неполным; часть старых записей "
        "могла не попасть в просмотр." + counts + " Не утверждай, что пользователь "
        "никогда не сообщал соответствующую информацию, только потому что она "
        "не найдена сейчас. Не выдумывай воспоминания; обозначь неполноту и при "
        "необходимости уточни у пользователя."
    )
