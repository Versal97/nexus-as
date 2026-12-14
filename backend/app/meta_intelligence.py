"""VERSAL Meta-Intelligence Engine.

A deterministic, offline review layer. It does not claim to prove truth: lexical
evidence overlap is a triage signal, and human review remains required.
"""
import re
from collections import Counter
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/meta-intelligence", tags=["meta-intelligence"])

STOP_WORDS = {
    "это", "как", "что", "для", "при", "или", "если", "the", "and", "for",
    "with", "from", "that", "this", "are", "was", "were", "into", "about",
    "есть", "быть", "был", "была", "были", "его", "её", "они", "она", "оно",
    "может", "можно", "нужно", "также", "очень", "только", "уже", "после",
}

class ReviewIn(BaseModel):
    task: str = Field(min_length=3, max_length=12000)
    answer: str = Field(min_length=1, max_length=20000)
    evidence: list[str] = Field(default_factory=list, max_length=20)
    known_conflicts: list[str] = Field(default_factory=list, max_length=10)
    stakes: str = Field(default="normal", pattern="^(low|normal|high|critical)$")


def _tokens(text: str) -> set[str]:
    return {
        token.casefold() for token in re.findall(r"[\w-]{3,}", text or "")
        if token.casefold() not in STOP_WORDS
    }


def classify_task(task: str) -> str:
    value = task.casefold()
    groups = {
        "coding": ("код", "программ", "функци", "bug", "python", "javascript", "api"),
        "research": ("исслед", "найди", "источник", "сравни", "актуаль", "research"),
        "planning": ("план", "стратег", "этап", "организ", "roadmap"),
        "decision": ("выбрать", "решить", "стоит ли", "рекоменд", "оценить"),
    }
    for kind, terms in groups.items():
        if any(term in value for term in terms):
            return kind
    return "reasoning"


def _sentences(answer: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", answer) if part.strip()]


def review_answer(body: ReviewIn) -> dict:
    """Return bounded, explainable checks; never assert factual correctness."""
    task_type = classify_task(body.task)
    evidence_tokens = _tokens(" ".join(body.evidence))
    sentences = _sentences(body.answer)[:40]
    assessed = []
    for sentence in sentences:
        words = _tokens(sentence)
        if not words:
            continue
        overlap = len(words & evidence_tokens)
        ratio = overlap / len(words) if evidence_tokens else None
        assessed.append({
            "text": sentence[:500],
            "evidence_overlap": round(ratio, 3) if ratio is not None else None,
            "signal": (
                "some_overlap" if ratio is not None and ratio >= 0.25
                else "low_overlap" if ratio is not None
                else "not_assessed"
            ),
        })

    evidence_state = "provided" if body.evidence else "not_provided"
    low_overlap = sum(item["signal"] == "low_overlap" for item in assessed)
    total_assessed = sum(item["signal"] != "not_assessed" for item in assessed)
    overlap_rate = (
        round((total_assessed - low_overlap) / total_assessed, 3)
        if total_assessed else None
    )
    conflicts = [item.strip()[:400] for item in body.known_conflicts if item.strip()]
    risk = "critical" if body.stakes == "critical" else body.stakes
    if conflicts:
        decision = "revise"
        reason = "Перед выводом нужно разрешить явно переданные противоречия."
    elif not body.evidence:
        decision = "needs_evidence"
        reason = "Источники не переданы; фактическая точность не проверялась."
    elif body.stakes in {"high", "critical"}:
        decision = "human_review"
        reason = "Для задачи с высоким влиянием требуется независимая проверка человеком."
    elif low_overlap:
        decision = "needs_review"
        reason = "Часть предложений имеет слабое лексическое совпадение с материалами."
    else:
        decision = "ready_with_caveats"
        reason = "Проверки пройдены по ограниченной эвристике; это не доказательство истинности."

    if not assessed:
        uncertainty = "high"
    elif not body.evidence or conflicts or low_overlap:
        uncertainty = "high"
    elif body.stakes in {"high", "critical"}:
        uncertainty = "medium"
    else:
        uncertainty = "low"

    strategies = {
        "coding": ["уточнить требования", "проверить граничные случаи", "запустить тесты в изоляции", "проверить безопасность изменений"],
        "research": ["собрать независимые источники", "сверить даты и первоисточники", "сопоставить противоречия", "отделить факты от выводов"],
        "planning": ["определить критерии успеха", "разбить работу на этапы", "оценить риски и зависимости", "проверить результат по критериям"],
        "decision": ["сформулировать варианты", "сравнить доказательства и риски", "проверить альтернативы", "зафиксировать неопределённость"],
        "reasoning": ["уточнить допущения", "разделить факты и гипотезы", "проверить контраргументы", "сформулировать вывод с ограничениями"],
    }
    return {
        "engine": "VERSAL META-INTELLIGENCE",
        "engine_version": "1.0.0",
        "mode": "deterministic_offline_review",
        "task_type": task_type,
        "stakes": risk,
        "strategy": strategies[task_type],
        "verification": {
            "evidence_state": evidence_state,
            "sentences_reviewed": len(assessed),
            "evidence_overlap_rate": overlap_rate,
            "sentence_checks": assessed,
            "known_conflicts": conflicts,
            "uncertainty": uncertainty,
            "decision": decision,
            "reason": reason,
            "limitations": [
                "Лексическое совпадение не доказывает истинность утверждения.",
                "Без переданных источников фактическая проверка не выполняется.",
                "Это не независимая модель-судья и не обучение весов модели.",
            ],
        },
        "autonomy": {
            "code_executed": False,
            "external_actions": False,
            "production_changed": False,
            "human_approval_required_for_changes": True,
        },
    }


@router.get("/status", dependencies=[Depends(auth)])
def meta_intelligence_status():
    return {
        "engine": "VERSAL META-INTELLIGENCE",
        "version": "1.0.0",
        "available": True,
        "mode": "deterministic_offline_review",
        "provider_requests_per_review": 0,
        "capabilities": [
            "task_classification", "strategy_selection", "evidence_overlap_triage",
            "conflict_awareness", "uncertainty_reporting", "human_review_gating",
        ],
        "limitations": [
            "Эвристическая проверка не подтверждает истинность фактов.",
            "Внешние источники автоматически не загружаются.",
            "Изменения production не выполняются.",
        ],
    }


@router.post("/review", dependencies=[Depends(auth)])
def meta_intelligence_review(body: ReviewIn):
    return review_answer(body)
