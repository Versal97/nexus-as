"""Bounded multi-agent council and evidence-tracked experiments for VERSAL Evolution 4.0."""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
import logging
from openai import OpenAI
from pydantic import BaseModel, Field

from .config import OPENAI_API_KEY, MODEL
from .db import connect
from .security import auth
from .model_json import parse_json_object
from .provider_errors import provider_error_detail

router = APIRouter(prefix="/v1/evolution/lab", tags=["evolution-lab"])
logger = logging.getLogger(__name__)
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

ROLES = [
    ("architect", "Архитектор систем", "Архитектура, масштабируемость, стоимость и надёжность."),
    ("researcher", "Научный исследователь", "Современные методы, качество доказательств и проверяемые гипотезы."),
    ("critic", "Независимый критик безопасности", "Контрпримеры, приватность, злоупотребления, риски и возможность отката."),
]


class CouncilIn(BaseModel):
    objective: str = Field(default="Усилить интеллект, надёжность и способность VERSAL проверяемо улучшаться", min_length=8, max_length=1000)


class ExperimentResultIn(BaseModel):
    status: Literal["testing", "validated", "rejected"]
    observed_result: str = Field(min_length=3, max_length=1200)
    evidence: str = Field(min_length=3, max_length=2000)
    metric_value: str = Field(default="", max_length=300)


def init_evolution_lab_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS evolution_lab_reviews (
                id TEXT PRIMARY KEY,
                objective TEXT NOT NULL,
                review_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS evolution_experiments (
                id TEXT PRIMARY KEY,
                review_id TEXT NOT NULL,
                name TEXT NOT NULL,
                hypothesis TEXT NOT NULL,
                metric TEXT NOT NULL,
                method TEXT NOT NULL,
                success_threshold TEXT NOT NULL,
                status TEXT NOT NULL,
                observed_result TEXT NOT NULL DEFAULT '',
                evidence TEXT NOT NULL DEFAULT '',
                metric_value TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS evolution_experiments_updated ON evolution_experiments(updated_at)")


def _output(response):
    return parse_json_object(getattr(response, "output_text", "") or "")

def _clean_experiment(data):
    if not isinstance(data, dict):
        raise ValueError("Эксперимент должен быть объектом.")
    fields = {}
    for key, limit in (("name", 140), ("hypothesis", 500), ("metric", 240), ("method", 700), ("success_threshold", 300)):
        value = str(data.get(key, "")).strip()[:limit]
        if not value:
            raise ValueError("В эксперименте отсутствует поле: " + key)
        fields[key] = value
    return fields


def run_council(body: CouncilIn):
    if client is None:
        raise HTTPException(503, "Модельный API не настроен на сервере.")
    with connect() as db:
        rows = db.execute(
            "SELECT name, status, metric, metric_value, observed_result, evidence "
            "FROM evolution_experiments WHERE status IN ('validated','rejected') "
            "ORDER BY updated_at DESC LIMIT 10"
        ).fetchall()
    prior_evidence = [dict(row) for row in rows]
    payload = {
        "project": "VERSAL AI",
        "objective": body.objective,
        "previous_experiment_outcomes": prior_evidence,
        "boundaries": [
            "Используй только цель и обезличенные результаты экспериментов; не запрашивай чат, память, секреты или production-данные.",
            "Отделяй факты от гипотез; не выдумывай результаты тестов и доступные инструменты.",
            "Не предлагай обучение весов модели, самостоятельный доступ к секретам, выполнение кода или деплой.",
            "Предложи один минимальный эксперимент с измерителем и критерием успеха.",
            "Верни только JSON: assessment, risks (массив строк), experiment с name, hypothesis, metric, method, success_threshold.",
        ],
    }
    perspectives = []
    try:
        for role_id, role_name, specialty in ROLES:
            response = client.responses.create(
                model=MODEL,
                instructions=(
                    "Ты — независимый специалист совета VERSAL: " + role_name + ". "
                    + specialty + " Оцени только предоставленные данные. "
                    "Не соглашайся автоматически с другими ролями; укажи неопределённость. "
                    "Верни только JSON с assessment, risks и experiment."
                ),
                input=json.dumps(payload, ensure_ascii=False),
                max_output_tokens=900,
                store=False,
            )
            result = _output(response)
            experiment = _clean_experiment(result.get("experiment"))
            assessment = str(result.get("assessment", "")).strip()[:1000]
            risks = result.get("risks", [])
            if not assessment or not isinstance(risks, list):
                raise ValueError("Неполный ответ участника совета.")
            perspectives.append({
                "role": role_id,
                "name": role_name,
                "assessment": assessment,
                "risks": [str(item).strip()[:300] for item in risks[:5]],
                "experiment": experiment,
            })
        synthesis_input = {"objective": body.objective, "perspectives": perspectives}
        response = client.responses.create(
            model=MODEL,
            instructions=(
                "Ты — председатель совета VERSAL. Сопоставь три независимые оценки, "
                "покажи согласие и разногласия, выбери минимальный безопасный эксперимент. "
                "Не выдумывай факты. Верни только JSON с title, consensus, disagreements "
                "и experiment (name, hypothesis, metric, method, success_threshold)."
            ),
            input=json.dumps(synthesis_input, ensure_ascii=False),
            max_output_tokens=1100,
            store=False,
        )
        final = _output(response)
        experiment = _clean_experiment(final.get("experiment"))
        title = str(final.get("title", "")).strip()[:160]
        consensus = str(final.get("consensus", "")).strip()[:1200]
        disagreements = final.get("disagreements", [])
        if not title or not consensus or not isinstance(disagreements, list):
            raise ValueError("Неполный итог совета.")
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Evolution council review failed")
        raise HTTPException(502, "Совет не смог сформировать проверяемый результат. " + provider_error_detail(exc)) from exc

    review_id = str(uuid.uuid4())
    experiment_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    report = {
        "title": title,
        "consensus": consensus,
        "disagreements": [str(item).strip()[:500] for item in disagreements[:5]],
        "perspectives": perspectives,
        "experiment": experiment,
        "prior_outcomes_considered": len(prior_evidence),
    }
    with connect() as db:
        db.execute(
            "INSERT INTO evolution_lab_reviews(id, objective, review_json, created_at) VALUES (?, ?, ?, ?)",
            (review_id, body.objective, json.dumps(report, ensure_ascii=False), now),
        )
        db.execute(
            "INSERT INTO evolution_experiments(id, review_id, name, hypothesis, metric, method, success_threshold, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'proposed', ?, ?)",
            (experiment_id, review_id, experiment["name"], experiment["hypothesis"], experiment["metric"],
             experiment["method"], experiment["success_threshold"], now, now),
        )
    return {
        "review_id": review_id,
        "created_at": now,
        "report": report,
        "experiment_id": experiment_id,
        "status": "proposed",
        "scope": "objective_and_prior_experiment_evidence_only",
        "private_conversation_data_used": False,
        "code_executed": False,
        "production_changed": False,
        "deployment_started": False,
        "human_evidence_required": True,
    }


@router.post("/council/review", dependencies=[Depends(auth)])
def council_review(body: CouncilIn):
    return run_council(body)


@router.get("/experiments", dependencies=[Depends(auth)])
def list_experiments(limit: int = 20):
    limit = max(1, min(int(limit), 50))
    with connect() as db:
        rows = db.execute(
            "SELECT id, review_id, name, hypothesis, metric, method, success_threshold, status, "
            "observed_result, evidence, metric_value, created_at, updated_at "
            "FROM evolution_experiments ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows)}


@router.post("/experiments/{experiment_id}/result", dependencies=[Depends(auth)])
def record_experiment_result(experiment_id: str, body: ExperimentResultIn):
    if body.status in {"validated", "rejected"} and not body.metric_value.strip():
        raise HTTPException(422, "Для итогового решения укажи измеренное значение метрики.")
    now = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        row = db.execute("SELECT id FROM evolution_experiments WHERE id = ?", (experiment_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Эксперимент не найден.")
        db.execute(
            "UPDATE evolution_experiments SET status = ?, observed_result = ?, evidence = ?, metric_value = ?, updated_at = ? WHERE id = ?",
            (body.status, body.observed_result, body.evidence, body.metric_value, now, experiment_id),
        )
    return {"id": experiment_id, "status": body.status, "updated_at": now, "human_recorded": True}
