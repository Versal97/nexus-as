"""Bounded lexical retrieval for VERSAL's existing long-term memory store."""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from typing import Any

_WORDS = re.compile(r"[a-zа-яё0-9]{2,}", re.IGNORECASE)
RETRIEVAL_PAGE_SIZE = 500
RETRIEVAL_SCAN_LIMIT = 5000


def retrieve_session_memories(db, session_id: str, query: str, *, limit: int = 6,
                              max_chars: int = 2400, record_access: bool = True, return_metadata: bool = False):
    """Rank relevant active memories with a bounded scan and explicit coverage."""
    empty_result = {"items": [], "coverage": {
        "available_records": 0, "scanned_records": 0,
        "scan_limit": RETRIEVAL_SCAN_LIMIT, "complete": False,
        "query_succeeded": False, "skipped": True,
    }}
    if not isinstance(session_id, str) or not session_id or len(session_id) > 128:
        return empty_result if return_metadata else []
    if not isinstance(query, str):
        return empty_result if return_metadata else []
    query = query.strip().casefold()[:2000]
    tokens = {word for word in _WORDS.findall(query) if len(word) >= 3}
    if not tokens and not query:
        return empty_result if return_metadata else []

    now = datetime.now(timezone.utc)
    ranked = []
    cursor = None
    scanned = 0
    available = 0
    query_succeeded = True
    try:
        available = int(db.execute(
            "SELECT COUNT(*) AS n FROM hypermemory_records "
            "WHERE session_id = ? AND status = 'active'",
            (session_id,),
        ).fetchone()["n"])
    except Exception:
        query_succeeded = False
    while query_succeeded and scanned < RETRIEVAL_SCAN_LIMIT:
        page_size = min(RETRIEVAL_PAGE_SIZE, RETRIEVAL_SCAN_LIMIT - scanned)
        try:
            if cursor is None:
                rows = db.execute(
                    "SELECT id, content, memory_type, tags_json, confidence, importance, "
                    "source, created_at FROM hypermemory_records "
                    "WHERE session_id = ? AND status = 'active' "
                    "ORDER BY created_at DESC, id DESC LIMIT ?",
                    (session_id, page_size),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT id, content, memory_type, tags_json, confidence, importance, "
                    "source, created_at FROM hypermemory_records "
                    "WHERE session_id = ? AND status = 'active' "
                    "AND (created_at < ? OR (created_at = ? AND id < ?)) "
                    "ORDER BY created_at DESC, id DESC LIMIT ?",
                    (session_id, cursor[0], cursor[0], cursor[1], page_size),
                ).fetchall()
        except Exception:
            query_succeeded = False
            break
        if not rows:
            break
        scanned += len(rows)

        for row in rows:
            content = str(row["content"] or "")[:4000]
            try:
                tags = json.loads(row["tags_json"] or "[]")
            except (TypeError, ValueError):
                tags = []
            if not isinstance(tags, list):
                tags = []
            tags = [tag[:160] for tag in tags if isinstance(tag, str) and tag.strip()][:64]
            content_tokens = {word for word in _WORDS.findall(content.casefold()) if len(word) >= 3}
            tag_tokens = {word for tag in tags
                          for word in _WORDS.findall(tag.casefold()) if len(word) >= 3}
            overlap = len(tokens & content_tokens)
            tag_overlap = len(tokens & tag_tokens)
            phrase = bool(query and query in content.casefold())
            if not overlap and not tag_overlap and not phrase:
                continue
            created_at = str(row["created_at"] or "")
            created_epoch = 0.0
            try:
                created = datetime.fromisoformat(created_at)
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                created_epoch = created.timestamp()
                age_days = max(0.0, (now - created).total_seconds() / 86400)
                recency = 1.0 / (1.0 + age_days / 30.0)
            except (TypeError, ValueError, OverflowError, OSError):
                recency = 0.0
            try:
                importance = max(1, min(5, int(row["importance"] or 1)))
            except (TypeError, ValueError, OverflowError):
                importance = 1
            try:
                confidence = float(row["confidence"] or 0.0)
                if not math.isfinite(confidence):
                    confidence = 0.0
                confidence = max(0.0, min(1.0, confidence))
            except (TypeError, ValueError, OverflowError):
                confidence = 0.0
            score = overlap * 3.0 + tag_overlap * 2.0 + (2.0 if phrase else 0.0)
            score += importance * 0.25 + confidence * 0.5 + recency
            ranked.append((score, created_epoch, str(row["id"]), {
                "id": str(row["id"]), "content": content,
                "type": str(row["memory_type"] or "fact")[:24],
                "tags": [tag[:40] for tag in tags[:12]],
                "confidence": confidence, "importance": importance,
                "source": str(row["source"] or "")[:32],
                "created_at": created_at[:40],
                "relevance_score": round(score, 3), "is_verified_fact": False,
            }))
        last = rows[-1]
        cursor = (last["created_at"], last["id"])
        if len(rows) < page_size:
            break

    # Relevance remains primary; equal scores prefer newer records deterministically.
    ranked.sort(key=lambda entry: (-entry[0], -entry[1], entry[2]))
    selected, used = [], 0
    for _, _, _, item in ranked:
        cost = len(item["content"]) + 160
        if len(selected) >= max(1, min(limit, 12)):
            break
        if used + cost > max(256, min(max_chars, 4000)):
            continue
        selected.append(item)
        used += cost
    if selected and record_access:
        timestamp = now.isoformat()
        try:
            db.executemany(
                "UPDATE hypermemory_records SET access_count = access_count + 1, "
                "last_accessed_at = ? WHERE id = ? AND session_id = ? AND status = 'active'",
                [(timestamp, item["id"], session_id) for item in selected],
            )
        except Exception:
            # Access analytics are best-effort; a read-only or degraded store
            # must not suppress otherwise valid memory retrieval.
            pass
    coverage = {
        "available_records": available,
        "scanned_records": scanned,
        "scan_limit": RETRIEVAL_SCAN_LIMIT,
        "complete": query_succeeded and scanned >= available,
        "query_succeeded": query_succeeded,
    }
    return {"items": selected, "coverage": coverage} if return_metadata else selected
