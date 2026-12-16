"""VERSAL Omega meta-architecture.

A bounded coordination and audit layer over existing VERSAL research modules.
It reports operational checks, not consciousness, omniscience, or proof of truth.
"""
import re
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/meta-architecture", tags=["meta-architecture"])

LAYERS = [
    {"id": "metacognition", "name": "Метапознание", "scope": "анализ стратегии и ограничений рассуждения", "mode": "bounded_review"},
    {"id": "epistemology", "name": "Эпистемология", "scope": "разделение фактов, гипотез и неизвестного", "mode": "evidence_aware"},
    {"id": "causality", "name": "Причинность", "scope": "проверка заявленных причинных связей", "mode": "hypothesis_only"},
    {"id": "world_models", "name": "Модели мира", "scope": "сопоставление моделей и допущений", "mode": "model_comparison"},
    {"id": "possibility", "name": "Пространство возможностей", "scope": "генерация альтернативных гипотез", "mode": "human_review"},
    {"id": "self_evolution", "name": "Саморазвитие", "scope": "оценка предложений об улучшении", "mode": "approval_gated"},
    {"id": "governance", "name": "Независимый контроль", "scope": "безопасность, аудит и человеческое одобрение", "mode": "mandatory"},
]

class MetaAssessmentIn(BaseModel):
    question: str = Field(min_length=3, max_length=8000)
    candidate: str = Field(min_length=1, max_length=12000)
    evidence: list[str] = Field(default_factory=list, max_length=20)
    assumptions: list[str] = Field(default_factory=list, max_length=20)
    alternatives: list[str] = Field(default_factory=list, max_length=10)
    stakes: str = Field(default="normal", pattern="^(low|normal|high|critical)$")

def _terms(value: str) -> set[str]:
    return {x.casefold() for x in re.findall(r"[\w-]{3,}", value or "")}

def assess(body: MetaAssessmentIn) -> dict:
    evidence_text = " ".join(body.evidence)
    evidence_terms = _terms(evidence_text)
    candidate_terms = _terms(body.candidate)
    overlap = (
        round(len(candidate_terms & evidence_terms) / len(candidate_terms), 3)
        if candidate_terms and evidence_terms else None
    )
    absolute_words = ("всегда", "никогда", "гарантированно", "безошибочно", "доказано", "100%", "always", "never", "guaranteed")
    absolute_claims = [
        sentence.strip()[:300]
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", body.candidate)
        if any(word in sentence.casefold() for word in absolute_words)
    ]
    conflicts = []
    if not body.evidence:
        decision = "needs_evidence"
        uncertainty = "high"
        reasons = ["Источники не предоставлены; фактическая точность не установлена."]
    elif body.stakes in {"high", "critical"}:
        decision = "human_review"
        uncertainty = "high" if overlap is None or overlap < 0.2 else "medium"
        reasons = ["Высокая цена ошибки требует независимой проверки человеком."]
    elif overlap is None or overlap < 0.2:
        decision = "needs_review"
        uncertainty = "high"
        reasons = ["Низкое лексическое совпадение — сигнал для проверки, а не доказательство ошибки."]
    else:
        decision = "ready_with_caveats"
        uncertainty = "medium"
        reasons = ["Есть лексическое пересечение с переданными материалами; истинность этим не доказана."]
    if absolute_claims:
        if decision == "ready_with_caveats":
            decision = "needs_review"
        uncertainty = "high"
        reasons.append("Обнаружены абсолютные формулировки, требующие отдельного обоснования.")
    if body.assumptions:
        reasons.append("Допущения перечислены отдельно и должны проверяться независимо.")
    if body.alternatives:
        reasons.append("Альтернативы сохранены для сравнительной проверки.")
    if body.stakes in {"high", "critical"} and decision != "human_review":
        decision = "human_review"
    return {
        "engine": "VERSAL OMEGA META-ARCHITECTURE",
        "version": "1.0.0",
        "question": body.question,
        "layers": LAYERS,
        "assessment": {
            "decision": decision,
            "uncertainty": uncertainty,
            "evidence_count": len(body.evidence),
            "candidate_evidence_overlap": overlap,
            "assumptions": body.assumptions,
            "alternatives": body.alternatives,
            "absolute_claims_flagged": absolute_claims,
            "conflicts_supplied": conflicts,
            "reasons": reasons,
            "limitations": [
                "Лексическое пересечение не является проверкой истинности.",
                "Система не доказывает наличие сознания и не обладает всезнанием.",
                "Причинные и научные гипотезы требуют внешних данных и независимой проверки.",
            ],
        },
        "governance": {
            "code_execution": False,
            "external_actions": False,
            "production_mutation": False,
            "autonomous_model_training": False,
            "human_approval_required_for_changes": True,
        },
    }

@router.get("/status", dependencies=[Depends(auth)])
def meta_architecture_status():
    return {
        "engine": "VERSAL OMEGA META-ARCHITECTURE",
        "version": "1.0.0",
        "available": True,
        "mode": "bounded_multi_layer_coordination",
        "layers": LAYERS,
        "integrated_routes": [
            "/v1/meta-intelligence", "/v1/consciousness", "/v1/reasoning-lab",
            "/v1/global-evolution", "/v1/research", "/v1/scientific-lab",
            "/v1/mind-forge", "/v1/knowledge",
        ],
        "limitations": [
            "Наличие маршрута не гарантирует доступность внешнего провайдера.",
            "Статус слоя описывает программную интеграцию, а не человеческое сознание.",
        ],
        "governance": {
            "production_mutation": False,
            "human_approval_required_for_changes": True,
        },
    }

@router.post("/assess", dependencies=[Depends(auth)])
def meta_architecture_assess(body: MetaAssessmentIn):
    return assess(body)
