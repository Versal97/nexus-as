"""Human-reviewed, consent-gated dataset curation for VERSAL LoRA training.

No chat history is collected automatically. Only explicitly submitted examples
can enter the pending queue, and only approved records can be exported.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .db import connect
from .security import auth
from .session_authorization import account_session_auth

router = APIRouter(prefix="/v1/training-data", tags=["training-data"])


class TrainingMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class TrainingExampleIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    messages: list[TrainingMessage] = Field(min_length=2, max_length=20)
    provenance: Literal["user_authored", "licensed", "public_domain", "explicitly_authorized"]
    consent_confirmed: bool
    dataset_tag: str = Field(default="default", min_length=1, max_length=64)


class TrainingReviewIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=500)


def _validate_messages(messages: list[TrainingMessage]) -> list[dict]:
    normalized = [{"role": item.role, "content": item.content.strip()} for item in messages]
    if any(not item["content"] for item in normalized):
        raise HTTPException(422, "Сообщения не должны быть пустыми.")
    if any(item["role"] == "system" for item in normalized[1:]):
        raise HTTPException(422, "System-сообщение допускается только в начале примера.")
    if normalized[-1]["role"] != "assistant":
        raise HTTPException(422, "Последнее сообщение должно быть ответом assistant.")
    if not any(item["role"] == "user" for item in normalized):
        raise HTTPException(422, "В примере должен присутствовать запрос user.")
    previous = None
    for item in normalized:
        if item["role"] == "assistant" and previous != "user":
            raise HTTPException(422, "Каждый ответ assistant должен следовать за сообщением user.")
        previous = item["role"]
    if sum(len(item["content"]) for item in normalized) > 12000:
        raise HTTPException(422, "Общий размер примера превышает 12 000 символов.")
    return normalized


def init_training_data_db():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS training_data_examples (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            messages_json TEXT NOT NULL,
            provenance TEXT NOT NULL,
            consent_confirmed INTEGER NOT NULL,
            dataset_tag TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            review_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            reviewed_at TEXT
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS training_data_session_status ON training_data_examples(session_id,status,created_at)")


def submit_training_example(body: TrainingExampleIn) -> dict:
    if body.consent_confirmed is not True:
        raise HTTPException(403, "Для добавления примера требуется явное подтверждение прав и согласия на обучение.")
    messages = _validate_messages(body.messages)
    record_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute(
            "INSERT INTO training_data_examples "
            "(id,session_id,messages_json,provenance,consent_confirmed,dataset_tag,created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (record_id, body.session_id, json.dumps(messages, ensure_ascii=False),
             body.provenance, 1, body.dataset_tag.strip(), created_at),
        )
    return {"id": record_id, "status": "pending", "requires_human_review": True,
            "automatic_training": False, "automatic_chat_collection": False}


def review_training_example(record_id: str, body: TrainingReviewIn) -> dict:
    reviewed_at = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        result = db.execute(
            "UPDATE training_data_examples SET status=?,review_note=?,reviewed_at=? "
            "WHERE id=? AND session_id=? AND status='pending' AND consent_confirmed=1",
            (body.decision, body.note.strip(), reviewed_at, record_id, body.session_id),
        )
        if result.rowcount == 0:
            raise HTTPException(404, "Ожидающий проверки пример не найден в этой сессии.")
    return {"id": record_id, "status": body.decision, "reviewed_at": reviewed_at,
            "export_eligible": body.decision == "approved"}


def export_approved_training_data(session_id: str) -> Response:
    with connect() as db:
        rows = db.execute(
            "SELECT messages_json FROM training_data_examples "
            "WHERE session_id=? AND status='approved' AND consent_confirmed=1 "
            "ORDER BY created_at,id",
            (session_id,),
        ).fetchall()
    if not rows:
        raise HTTPException(404, "В этой сессии пока нет одобренных примеров для экспорта.")
    lines = [json.dumps({"messages": json.loads(row["messages_json"])}, ensure_ascii=False)
             for row in rows]
    content = "\n".join(lines) + "\n"
    return Response(
        content=content,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": 'attachment; filename="versal-approved-training.jsonl"',
                 "X-Training-Examples": str(len(lines))},
    )


def list_training_examples(session_id: str, status: str = "pending", limit: int = 50) -> dict:
    if status not in {"pending", "approved", "rejected", "all"}:
        raise HTTPException(422, "Недопустимый фильтр статуса.")
    with connect() as db:
        if status == "all":
            rows = db.execute(
                "SELECT id,messages_json,provenance,dataset_tag,status,review_note,created_at,reviewed_at "
                "FROM training_data_examples WHERE session_id=? ORDER BY created_at DESC,id LIMIT ?",
                (session_id, limit),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id,messages_json,provenance,dataset_tag,status,review_note,created_at,reviewed_at "
                "FROM training_data_examples WHERE session_id=? AND status=? ORDER BY created_at DESC,id LIMIT ?",
                (session_id, status, limit),
            ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["messages"] = json.loads(item.pop("messages_json"))
        items.append(item)
    return {"items": items, "count": len(items), "session_id": session_id,
            "automatic_chat_collection": False}


@router.get("/examples", dependencies=[Depends(account_session_auth)])
def list_training_examples_route(
    session_id: str = Query(min_length=1, max_length=128),
    status: str = Query(default="pending", pattern="^(pending|approved|rejected|all)$"),
    limit: int = Query(default=50, ge=1, le=100),
):
    return list_training_examples(session_id, status, limit)


@router.post("/examples", dependencies=[Depends(account_session_auth)])
def create_training_example(body: TrainingExampleIn):
    return submit_training_example(body)


@router.post("/examples/{record_id}/review", dependencies=[Depends(account_session_auth)])
def review_training_example_route(record_id: str, body: TrainingReviewIn):
    return review_training_example(record_id, body)


@router.get("/export", dependencies=[Depends(account_session_auth)])
def export_training_data(session_id: str = Query(min_length=1, max_length=128)):
    return export_approved_training_data(session_id)


@router.get("/status", dependencies=[Depends(account_session_auth)])
def training_data_status(session_id: str = Query(default="default", min_length=1, max_length=128)):
    with connect() as db:
        row = db.execute(
            "SELECT COUNT(*) AS total,"
            "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending,"
            "SUM(CASE WHEN status='approved' AND consent_confirmed=1 THEN 1 ELSE 0 END) AS approved,"
            "SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) AS rejected "
            "FROM training_data_examples WHERE session_id=?",
            (session_id,),
        ).fetchone()
    return {"engine": "VERSAL TRAINING DATA GATE", "version": "1.0.0",
            "total": row["total"] or 0, "pending_review": row["pending"] or 0,
            "approved_for_export": row["approved"] or 0, "rejected": row["rejected"] or 0,
            "automatic_chat_collection": False, "automatic_training": False,
            "export_requires_human_approval": True}
