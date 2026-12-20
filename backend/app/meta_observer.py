"""Reusable VERSAL Meta-Observer for chat and standalone audits.

The observer evaluates deterministic presentation/process signals only. It does
not verify factual correctness, browse sources, retain a separate answer copy,
or change state.
"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .omni_intelligence import observe_outputs
from .versal_ai6 import build_ai6_quality_summary
from .security import auth

MAX_CHAT_AUDIT_CHARS = 12000


def audit_chat_answer(task: str, answer: str, stakes: str = "normal") -> dict:
    """Audit a completed chat answer without another model/provider call."""
    text = str(answer or "")
    report = observe_outputs([{
        "provider": "versal-core",
        "status": "completed" if text.strip() else "failed",
        "answer": text[:MAX_CHAT_AUDIT_CHARS],
    }], stakes)
    report["input_truncated"] = len(text) > MAX_CHAT_AUDIT_CHARS
    report["chat_integration"] = True
    report["review_stakes"] = stakes
    return report


def build_chat_quality_review(report: dict) -> dict:
    """Adapt the local post-generation observer into the shared AI6 quality schema.

    No model/provider call is made here. Medium-priority presentation signals
    remain informational; high/critical risk and explicit failures require review.
    """
    check = {
        "adapter_id": "chat_post_generation_meta_observer",
        "module": "omni_intelligence.observe_outputs",
        "status": "completed",
        "result": report if isinstance(report, dict) else {},
    }
    quality = build_ai6_quality_summary(
        [check],
        str(report.get("review_stakes", "normal")) if isinstance(report, dict) else "normal",
    )
    quality["mode"] = "post_generation_chat_review"
    quality["factual_verification"] = {
        "performed": False,
        "external_sources_checked": False,
        "claims_independently_verified": False,
    }
    quality["execution"] = {
        "provider_calls": 0,
        "memory_write": False,
        "code_execution": False,
        "external_actions": False,
        "production_changes": False,
    }
    return quality


def meta_observer_chat_note(report: dict) -> str:
    """Return the shared AI6 quality summary as a concise note in normal chat."""
    quality = build_chat_quality_review(report)
    priority = str(report.get("review_priority", "normal"))
    if quality.get("human_review_required"):
        level = "критический" if priority == "critical" else "высокий"
        note = (
            f"Контроль качества VERSAL: {level} уровень риска — требуется проверка человеком. "
            "Проверка основана на структурных и языковых сигналах; фактическая точность и источники не проверялись."
        )
    else:
        note = (
            "Контроль качества VERSAL: ограниченная эвристическая проверка завершена. "
            "Слабые языковые сигналы отмечаются как информационные, а не как доказанные ошибки. "
            "Факты и источники не проверялись; вероятность истинности не рассчитывалась."
        )
    if report.get("input_truncated"):
        note += " Для аудита использована только часть ответа."
    return note

router = APIRouter(prefix="/v1/meta-observer", tags=["VERSAL Meta-Observer"])


class MetaObserverAnswer(BaseModel):
    provider: str = Field(default="versal-core", min_length=1, max_length=80)
    answer: str = Field(min_length=1, max_length=12000)


class MetaObserverAuditIn(BaseModel):
    task: str = Field(min_length=3, max_length=4000)
    answers: list[MetaObserverAnswer] = Field(min_length=1, max_length=3)
    stakes: Literal["low", "normal", "high", "critical"] = "normal"


@router.get("/status", dependencies=[Depends(auth)])
def meta_observer_status():
    return {
        "engine": "VERSAL META-OBSERVER",
        "version": "1.2.0",
        "available": True,
        "chat_integration": True,
        "integration_scope": "main_chat_post_generation_audit",
        "mode": "deterministic_heuristics",
        "checks": [
            "answer_length_signal",
            "explicit_uncertainty_language",
            "source_language_presence",
            "provider_failure_and_missing_answer",
            "risk_based_human_review",
        ],
        "fact_checking": False,
        "source_verification": False,
        "answer_retention": False,
        "code_execution": False,
        "production_changes": False,
    }


@router.post("/audit", dependencies=[Depends(auth)])
def audit_answers(body: MetaObserverAuditIn):
    """Audit supplied answer text without making provider calls or storing content."""
    results = [
        {"provider": item.provider, "status": "completed", "answer": item.answer}
        for item in body.answers
    ]
    report = observe_outputs(results, body.stakes)
    return {
        "engine": "VERSAL META-OBSERVER",
        "version": "1.2.0",
        "task": body.task,
        "audit": report,
        "execution": {
            "provider_calls": 0,
            "answer_retention": False,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
        "notice": (
            "Это эвристический аудит структуры и языковых сигналов. "
            "Он не подтверждает истинность ответа и не проверяет источники."
        ),
    }
