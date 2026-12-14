"""VERSAL Meta-Intelligence Engine.

A deterministic, offline review layer. It does not claim to prove truth: lexical
evidence overlap is a triage signal, and human review remains required.
"""
import re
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


TASK_GROUPS = {
    "coding": ("код", "программ", "функци", "bug", "python", "javascript", "api", "тест"),
    "research": ("исслед", "найди", "источник", "сравни", "актуаль", "research", "проверь данные"),
    "planning": ("план", "стратег", "этап", "организ", "roadmap", "дорожная карта"),
    "decision": ("выбрать", "решить", "стоит ли", "рекоменд", "оценить", "альтернатив"),
}


def classify_task_details(task: str) -> dict:
    """Score task families without silently discarding mixed-task signals."""
    value = (task or "").casefold()
    scores = {
        kind: sum(1 for term in terms if term in value)
        for kind, terms in TASK_GROUPS.items()
    }
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    matched = [(kind, score) for kind, score in ranked if score > 0]
    if not matched:
        return {
            "primary": "reasoning",
            "confidence": 0.0,
            "secondary": [],
            "scores": scores,
        }
    total = sum(score for _, score in matched)
    primary, top_score = matched[0]
    return {
        "primary": primary,
        "confidence": round(top_score / total, 3),
        "secondary": [kind for kind, _ in matched[1:]],
        "scores": scores,
    }


def classify_task(task: str) -> str:
    return classify_task_details(task)["primary"]


def _sentences(answer: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", answer) if part.strip()]


def review_answer(body: ReviewIn) -> dict:
    """Return bounded, explainable checks; never assert factual correctness."""
    task_classification = classify_task_details(body.task)
    task_type = task_classification["primary"]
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
        "task_classification": task_classification,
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
        "version": "1.1.0",
        "available": True,
        "mode": "deterministic_multi_role_review",
        "provider_requests_per_review": 0,
        "deliberation_roles": ["strategist", "researcher", "skeptic", "verifier", "governor"],
        "capabilities": [
            "task_classification", "mixed_task_routing", "classification_confidence", "strategy_selection", "evidence_overlap_triage",
            "conflict_awareness", "uncertainty_reporting", "human_review_gating",
            "multi_role_deliberation", "critic_pass", "governance_decision",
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



class DeliberateIn(BaseModel):
    task: str = Field(min_length=3, max_length=12000)
    candidate_answer: str = Field(min_length=1, max_length=20000)
    evidence: list[str] = Field(default_factory=list, max_length=20)
    known_conflicts: list[str] = Field(default_factory=list, max_length=10)
    stakes: str = Field(default="normal", pattern="^(low|normal|high|critical)$")


def deliberate(body: DeliberateIn) -> dict:
    """Run five transparent deterministic roles; no LLM calls or side effects."""
    review = review_answer(ReviewIn(
        task=body.task,
        answer=body.candidate_answer,
        evidence=body.evidence,
        known_conflicts=body.known_conflicts,
        stakes=body.stakes,
    ))
    verification = review["verification"]
    task_type = review["task_type"]
    sentences = _sentences(body.candidate_answer)[:40]
    tokens = _tokens(body.candidate_answer)
    absolute_markers = (
        "всегда", "никогда", "гарантированно", "точно", "безошибочно",
        "100%", "always", "never", "guaranteed", "certainly",
    )
    unsupported_absolutes = [
        sentence[:300] for sentence in sentences
        if any(marker in sentence.casefold() for marker in absolute_markers)
    ]
    uncertainty_markers = (
        "возможно", "вероятно", "предполож", "неизвестно", "неопредел",
        "может быть", "possibly", "likely", "uncertain", "may be",
    )
    has_uncertainty_language = any(
        marker in body.candidate_answer.casefold() for marker in uncertainty_markers
    )

    roles = [
        {
            "role": "strategist",
            "finding": "Выбрал стратегию для типа задачи: " + task_type + ".",
            "actions": review["strategy"],
        },
        {
            "role": "researcher",
            "finding": (
                "Передано источников: " + str(len(body.evidence)) +
                "; состояние доказательств: " + verification["evidence_state"] + "."
            ),
            "actions": ["сверить каждый ключевой тезис с первоисточником", "зафиксировать дату и происхождение источника"],
        },
        {
            "role": "skeptic",
            "finding": (
                "Обнаружены абсолютные формулировки: " + str(len(unsupported_absolutes)) +
                "; явные противоречия: " + str(len(verification["known_conflicts"])) + "."
            ),
            "flags": unsupported_absolutes,
            "actions": ["проверить чрезмерно уверенные формулировки", "попытаться опровергнуть главный вывод"],
        },
        {
            "role": "verifier",
            "finding": (
                "Разобрано предложений: " + str(verification["sentences_reviewed"]) +
                "; лексическое совпадение: " + str(verification["evidence_overlap_rate"]) + "."
            ),
            "limitation": "Лексическое совпадение — только сигнал, не проверка фактической истинности.",
        },
        {
            "role": "governor",
            "finding": "Итоговое решение: " + verification["decision"] + ".",
            "decision": verification["decision"],
            "human_review_required": body.stakes in {"high", "critical"} or bool(verification["known_conflicts"]) or not body.evidence,
        },
    ]

    concerns = []
    if not body.evidence:
        concerns.append("Нет источников для фактологической проверки.")
    if verification["known_conflicts"]:
        concerns.append("Есть неразрешённые противоречия.")
    if unsupported_absolutes:
        concerns.append("Есть категоричные утверждения, требующие отдельного обоснования.")
    if verification["evidence_overlap_rate"] is not None and verification["evidence_overlap_rate"] < 1:
        concerns.append("Часть предложений слабо совпадает с переданными материалами.")
    if body.stakes in {"high", "critical"}:
        concerns.append("Высокая цена ошибки: требуется человеческое подтверждение.")

    # Conservative arbitration: the strictest applicable gate wins.
    if verification["decision"] == "revise":
        final_decision = "revise"
    elif body.stakes in {"high", "critical"}:
        final_decision = "human_review"
    elif not body.evidence:
        final_decision = "needs_evidence"
    elif verification["decision"] == "needs_review" or unsupported_absolutes:
        final_decision = "needs_review"
    else:
        final_decision = "ready_with_caveats"

    return {
        "engine": "VERSAL RECURSIVE INTELLIGENCE",
        "version": "1.0.0",
        "mode": "deterministic_multi_role_deliberation",
        "provider_requests": 0,
        "roles_executed": roles,
        "synthesis": {
            "task_type": task_type,
            "decision": final_decision,
            "uncertainty": (
                "high" if concerns or not has_uncertainty_language and not body.evidence
                else verification["uncertainty"]
            ),
            "concerns": concerns,
            "next_steps": [
                "Разрешить отмеченные проблемы.",
                "Получить независимые источники для ключевых утверждений.",
                "Повторить проверку после исправления ответа.",
            ] if final_decision != "ready_with_caveats" else [
                "Сохранить источники и ограничения вместе с результатом.",
                "Провести выборочную проверку ключевых утверждений.",
            ],
            "note": "Роли — детерминированные проверки, а не пять отдельных обученных моделей.",
        },
        "audit": {
            "role_count": len(roles),
            "candidate_answer_chars": len(body.candidate_answer),
            "evidence_count": len(body.evidence),
            "known_conflict_count": len(body.known_conflicts),
            "absolute_claim_count": len(unsupported_absolutes),
            "token_count": len(tokens),
            "human_approval_required_for_changes": True,
            "code_executed": False,
            "external_actions": False,
            "production_changed": False,
        },
    }


@router.post("/deliberate", dependencies=[Depends(auth)])
def meta_intelligence_deliberate(body: DeliberateIn):
    return deliberate(body)
