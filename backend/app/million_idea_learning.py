"""Evidence-gated conversion of million-idea proposals into active VERSAL prompt skills.

This creates reusable, session-scoped instruction skills after paired development and
independent holdout evidence. It does not train neural-network weights or execute proposals.
"""
import json
import re
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .advanced_intelligence import MILLION_IDEA_TOTAL, list_million_ideas
from .db import connect
from .open_ended_intelligence import (
    CandidateEvaluationIn,
    CandidateEvaluationItem,
    DIMENSIONS,
    build_candidate_evaluation,
    init_open_ended_db,
)
from .security import auth
from .session_authorization import account_session_auth
from .self_learning import _evaluate_proposal, init_learning_db

router = APIRouter(prefix="/idea-learning", tags=["million-idea-learning"])


class PrepareIdeaSkillIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    idea_id: str = Field(pattern=r"^idea-[0-9]{7}$")
    dimension: str = Field(min_length=1, max_length=64)


class EvaluateIdeaSkillIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    idea_id: str = Field(pattern=r"^idea-[0-9]{7}$")
    proposal_id: int = Field(ge=1)
    dimension: str = Field(min_length=1, max_length=64)
    baseline: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)
    candidate: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)
    holdout_baseline: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)
    holdout_candidate: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)


def init_idea_skill_db():
    init_learning_db()
    init_open_ended_db()
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS million_idea_skill_links (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                idea_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                dimension TEXT NOT NULL,
                proposal_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(session_id, idea_id),
                UNIQUE(session_id, proposal_id)
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS million_idea_skill_session "
            "ON million_idea_skill_links(session_id, ordinal)"
        )


def _idea_from_id(idea_id: str) -> dict:
    match = re.fullmatch(r"idea-([0-9]{7})", idea_id or "")
    if not match:
        raise HTTPException(422, "Некорректный идентификатор идеи.")
    ordinal = int(match.group(1))
    if ordinal >= MILLION_IDEA_TOTAL:
        raise HTTPException(404, "Идея не найдена в каталоге.")
    page = list_million_ideas(ordinal, 1)
    if not page["items"] or page["items"][0]["id"] != idea_id:
        raise HTTPException(404, "Идея не найдена в каталоге.")
    return page["items"][0]


def _skill_instruction(idea: dict) -> tuple[str, str]:
    first, second = idea["method_chain"]
    lens = idea["validation_lens"]
    content = (
        f"При решении задач в направлении «{idea['core']}» сначала примени метод "
        f"«{first['name']}»: {first['goal']} Затем примени метод «{second['name']}»: "
        f"{second['goal']} Перед выводом проверь результат через «{lens['name']}»: "
        f"{lens['goal']} Явно отмечай допущения, неопределённость и способ проверки."
    )
    rationale = (
        f"Стратегия создана из {idea['id']}; последовательность методов и проверочная "
        f"линза взяты из каталога VERSAL MILLION IDEA FORGE."
    )
    return content[:1000], rationale[:500]


@router.get("/next", dependencies=[Depends(account_session_auth)])
def next_unprepared_idea(
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    """Return the next sequential, not-yet-prepared idea for this session."""
    init_idea_skill_db()
    with connect() as db:
        row = db.execute(
            "SELECT COALESCE(MIN(CASE WHEN ordinal != expected_ordinal "
            "THEN expected_ordinal END), COUNT(*)) AS next_ordinal "
            "FROM ("
            "SELECT ordinal, ROW_NUMBER() OVER (ORDER BY ordinal) - 1 AS expected_ordinal "
            "FROM million_idea_skill_links WHERE session_id = ?"
            ")",
            (session_id,),
        ).fetchone()
    ordinal = int(row["next_ordinal"] or 0)
    if ordinal >= MILLION_IDEA_TOTAL:
        return {
            "complete": True,
            "prepared": MILLION_IDEA_TOTAL,
            "total": MILLION_IDEA_TOTAL,
            "note": "Все идеи каталога уже были подготовлены в этой сессии.",
        }
    idea = _idea_from_id(f"idea-{ordinal:07d}")
    dimension = list(DIMENSIONS)[ordinal % len(DIMENSIONS)]
    return {
        "complete": False,
        "session_id": session_id,
        "idea": idea,
        "suggested_dimension": dimension,
        "prepared_ideas": ordinal,
        "total": MILLION_IDEA_TOTAL,
        "next_step": "POST /prepare с idea_id и dimension; затем ручное одобрение и независимая оценка.",
    }


@router.post("/prepare", dependencies=[Depends(account_session_auth)])
def prepare_idea_skill(body: PrepareIdeaSkillIn):
    """Turn one catalog proposal into a pending skill proposal; do not activate it."""
    init_idea_skill_db()
    if body.dimension not in DIMENSIONS:
        raise HTTPException(422, "Неизвестное измерение способности.")
    idea = _idea_from_id(body.idea_id)
    content, rationale = _skill_instruction(idea)
    validation = _evaluate_proposal(content, rationale)
    if not validation["accepted"]:
        raise HTTPException(422, "Стратегия не прошла базовую проверку безопасности.")
    with connect() as db:
        # Serialize the existence check and both inserts. Without this lock,
        # concurrent retries can both observe no link and race on the UNIQUE key,
        # leaving one request with an avoidable 500 response.
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT proposal_id FROM million_idea_skill_links "
            "WHERE session_id = ? AND idea_id = ?",
            (body.session_id, body.idea_id),
        ).fetchone()
        if existing:
            return {
                "created": False,
                "idea_id": body.idea_id,
                "proposal_id": existing["proposal_id"],
                "status": "already_prepared",
                "next_step": "Проверьте /v1/learning/proposals и завершите ручное рассмотрение.",
            }
        cursor = db.execute(
            "INSERT INTO learning_proposals "
            "(session_id, content, rationale, quality_score, validation_json) "
            "VALUES (?, ?, ?, ?, ?)",
            (body.session_id, content, rationale, validation["quality_score"],
             json.dumps(validation["checks"], ensure_ascii=False)),
        )
        proposal_id = cursor.lastrowid
        db.execute(
            "INSERT INTO million_idea_skill_links "
            "(id, session_id, idea_id, ordinal, dimension, proposal_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), body.session_id, body.idea_id, idea["ordinal"],
             body.dimension, proposal_id, datetime.now(timezone.utc).isoformat()),
        )
    return {
        "created": True,
        "idea_id": body.idea_id,
        "proposal_id": proposal_id,
        "dimension": body.dimension,
        "proposal_status": "pending",
        "instruction_preview": content,
        "validation": validation,
        "automatic_training": False,
        "active_in_chat": False,
        "next_step": (
            f"После проверки одобрите предложение через POST /v1/learning/proposals/{proposal_id}/approve. "
            "Затем передайте paired baseline/candidate и независимый holdout в /evaluate."
        ),
    }


@router.post("/evaluate", dependencies=[Depends(account_session_auth)])
def evaluate_idea_skill(body: EvaluateIdeaSkillIn):
    """Evaluate an approved idea skill and create an isolated candidate only on a pass."""
    init_idea_skill_db()
    if body.dimension not in DIMENSIONS:
        raise HTTPException(422, "Неизвестное измерение способности.")
    idea = _idea_from_id(body.idea_id)
    if idea["id"] != body.idea_id:
        raise HTTPException(404, "Идея не найдена.")
    with connect() as db:
        link = db.execute(
            "SELECT dimension, proposal_id FROM million_idea_skill_links "
            "WHERE session_id = ? AND idea_id = ?",
            (body.session_id, body.idea_id),
        ).fetchone()
        proposal = db.execute(
            "SELECT content, status FROM learning_proposals "
            "WHERE id = ? AND session_id = ?",
            (body.proposal_id, body.session_id),
        ).fetchone()
        if not link or link["proposal_id"] != body.proposal_id:
            raise HTTPException(404, "Связь идеи с предложением не найдена в этой сессии.")
        if link["dimension"] != body.dimension:
            raise HTTPException(400, "Измерение не совпадает с подготовленным навыком.")
        if not proposal or proposal["status"] != "approved":
            raise HTTPException(409, "Сначала вручную одобрите предложение навыка.")
        existing = db.execute(
            "SELECT id FROM learning_versions WHERE session_id = ? AND proposal_id = ? "
            "AND status = 'candidate'",
            (body.session_id, body.proposal_id),
        ).fetchone()
        if existing:
            raise HTTPException(409, "Для этого предложения уже существует кандидат.")
    evaluation_input = CandidateEvaluationIn(
        session_id=body.session_id,
        dimension=body.dimension,
        baseline=body.baseline,
        candidate=body.candidate,
        holdout_baseline=body.holdout_baseline,
        holdout_candidate=body.holdout_candidate,
    )
    report = build_candidate_evaluation(evaluation_input)
    report["idea_id"] = body.idea_id
    report["proposal_id"] = body.proposal_id
    report["evidence_origin"] = "caller_submitted_benchmark_records"
    report["evidence_independently_verified"] = False
    evaluation_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    report["evaluation_id"] = evaluation_id
    report["created_at"] = created_at
    with connect() as db:
        # Revalidate under a write lock: two concurrent evaluations can both
        # pass the earlier read-only check before either creates a candidate.
        db.execute("BEGIN IMMEDIATE")
        link = db.execute(
            "SELECT dimension, proposal_id FROM million_idea_skill_links "
            "WHERE session_id = ? AND idea_id = ?",
            (body.session_id, body.idea_id),
        ).fetchone()
        proposal = db.execute(
            "SELECT content, status FROM learning_proposals "
            "WHERE id = ? AND session_id = ?",
            (body.proposal_id, body.session_id),
        ).fetchone()
        if not link or link["proposal_id"] != body.proposal_id:
            raise HTTPException(404, "Связь идеи с предложением не найдена в этой сессии.")
        if link["dimension"] != body.dimension:
            raise HTTPException(400, "Измерение не совпадает с подготовленным навыком.")
        if not proposal or proposal["status"] != "approved":
            raise HTTPException(409, "Сначала вручную одобрите предложение навыка.")
        existing = db.execute(
            "SELECT id FROM learning_versions WHERE session_id = ? AND proposal_id = ? "
            "AND status = 'candidate'",
            (body.session_id, body.proposal_id),
        ).fetchone()
        if existing:
            raise HTTPException(409, "Для этого предложения уже существует кандидат.")
        db.execute(
            "INSERT INTO open_ended_candidate_evaluations "
            "(id, session_id, dimension, decision, report_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (evaluation_id, body.session_id, body.dimension, report["decision"],
             json.dumps(report, ensure_ascii=False), created_at),
        )
        version_id = None
        if report["decision"] == "eligible_for_human_review":
            candidate_evaluation = {
                "score": 1.0,
                "passed": 1,
                "total": 1,
                "suite": "million-idea-skill-holdout-v1",
                "candidate_evidence": report,
            }
            cursor = db.execute(
                "INSERT INTO learning_versions "
                "(session_id, proposal_id, content, status, evaluation_json) "
                "VALUES (?, ?, ?, 'candidate', ?)",
                (body.session_id, body.proposal_id, proposal["content"],
                 json.dumps(candidate_evaluation, ensure_ascii=False)),
            )
            version_id = cursor.lastrowid
    return {
        "evaluation": report,
        "candidate_created": version_id is not None,
        "version_id": version_id,
        "model_weights_changed": False,
        "active_in_chat": False,
        "automatic_promotion": False,
        "note": (
            "Допуск означает прохождение числовых порогов по переданным парным результатам. "
            "Источники доказательств не проверяются автоматически; включение навыка требует "
            "отдельного ручного promote. Это обучение поведения через проверенную инструкцию, "
            "а не переобучение весов нейросети."
        ),
    }


@router.get("/skills", dependencies=[Depends(account_session_auth)])
def list_idea_skills(
    session_id: str = Query(default="default", min_length=1, max_length=128),
):
    """List prepared idea skills and their proposal/candidate/active state."""
    init_idea_skill_db()
    with connect() as db:
        rows = db.execute(
            "SELECT l.idea_id, l.ordinal, l.dimension, l.proposal_id, p.status AS proposal_status, "
            "v.id AS version_id, v.status AS version_status, v.activated_at "
            "FROM million_idea_skill_links l "
            "JOIN learning_proposals p ON p.id = l.proposal_id "
            "LEFT JOIN learning_versions v ON v.proposal_id = l.proposal_id "
            "AND v.session_id = l.session_id "
            "WHERE l.session_id = ? ORDER BY l.ordinal DESC LIMIT 100",
            (session_id,),
        ).fetchall()
    return {
        "session_id": session_id,
        "count": len(rows),
        "items": [dict(row) for row in rows],
        "note": "Активный навык применяется к ответам этой сессии через одобренную инструкцию.",
    }
