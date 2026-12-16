"""VERSAL Cognitive Horizons 18-37: bounded orchestration and self-evaluation.

This layer makes the 20 proposed horizons discoverable and turns a user objective
into an auditable work plan. It does not claim AGI, consciousness, autonomous
learning, verified novelty, or production self-modification.
"""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/horizons", tags=["VERSAL Cognitive Horizons"])

HORIZONS = [
    {"number": 18, "id": "adaptive_problem_framing", "name": "Адаптивная постановка задач", "purpose": "Переформулировать задачу несколькими способами и определить измеримый критерий успеха.", "signals": ["задач", "цель", "problem", "goal"], "output": "Набор формулировок и критериев"},
    {"number": 19, "id": "uncertainty_topology", "name": "Топология неопределённости", "purpose": "Картировать неизвестные, допущения, зависимости и критические пробелы данных.", "signals": ["неизвест", "риск", "uncertain", "assumption"], "output": "Реестр неизвестного и приоритетов проверки"},
    {"number": 20, "id": "hypothesis_compiler", "name": "Компилятор гипотез", "purpose": "Преобразовывать идеи в опровержимые гипотезы с наблюдаемыми предсказаниями.", "signals": ["гипотез", "иде", "hypothesis"], "output": "Гипотезы и условия опровержения"},
    {"number": 21, "id": "adversarial_countermodel", "name": "Атакующий контрмодельщик", "purpose": "Искать контрпримеры, альтернативные объяснения и режимы отказа.", "signals": ["провер", "ошиб", "контр", "test", "failure"], "output": "Контрпримеры и сценарии отказа"},
    {"number": 22, "id": "evidence_provenance", "name": "Генеалогия доказательств", "purpose": "Требовать происхождение, дату, тип и область применимости каждого доказательства.", "signals": ["источник", "доказ", "факт", "research", "evidence"], "output": "Схема происхождения доказательств"},
    {"number": 23, "id": "causal_intervention", "name": "Интервенционный причинный анализ", "purpose": "Разделять наблюдение и причинную гипотезу, проектировать проверяемые вмешательства.", "signals": ["причин", "влия", "эффект", "caus"], "output": "План причинной проверки"},
    {"number": 24, "id": "cross_domain_transfer", "name": "Междоменный перенос", "purpose": "Искать переносимые принципы из других дисциплин и отмечать границы аналогий.", "signals": ["междисцип", "аналог", "перенос", "domain"], "output": "Кандидаты переноса и ограничения"},
    {"number": 25, "id": "representation_search", "name": "Поиск представлений", "purpose": "Сравнивать альтернативные способы представления задачи до выбора метода.", "signals": ["модел", "представ", "структур", "representation"], "output": "Альтернативные представления"},
    {"number": 26, "id": "constraint_duality", "name": "Двойственность ограничений", "purpose": "Выявлять, какие ограничения мешают решению и какие создают полезную структуру.", "signals": ["огранич", "ресурс", "лимит", "constraint"], "output": "Карта ограничений и компромиссов"},
    {"number": 27, "id": "multi_horizon_planning", "name": "Многогоризонтное планирование", "purpose": "Сопоставлять краткосрочные, долгосрочные и системные последствия.", "signals": ["стратег", "долгоср", "план", "future"], "output": "Сценарии по временным горизонтам"},
    {"number": 28, "id": "resource_rationality", "name": "Ресурсная рациональность", "purpose": "Соотносить глубину анализа с бюджетом времени, вычислений и внешних вызовов.", "signals": ["ресурс", "бюджет", "стоим", "cost"], "output": "Ограниченный бюджет исследования"},
    {"number": 29, "id": "decision_value", "name": "Ценность информации", "purpose": "Определять, какое дополнительное наблюдение сильнее всего изменит решение.", "signals": ["данн", "измер", "информац", "decision"], "output": "Приоритет следующего измерения"},
    {"number": 30, "id": "robustness_envelope", "name": "Область устойчивости", "purpose": "Проверять, сохраняется ли вывод при изменении допущений и параметров.", "signals": ["устойчив", "чувств", "robust", "parameter"], "output": "Карта чувствительности"},
    {"number": 31, "id": "compositional_reasoning", "name": "Композиционное рассуждение", "purpose": "Разбивать сложную цель на проверяемые компоненты и проверять их интерфейсы.", "signals": ["систем", "компонент", "интеграц", "архитект"], "output": "Граф зависимостей компонентов"},
    {"number": 32, "id": "knowledge_conflict_resolution", "name": "Разрешение конфликтов знаний", "purpose": "Сохранять несовместимые утверждения до проверки, не усредняя противоречия.", "signals": ["противореч", "конфликт", "расхожд", "conflict"], "output": "Матрица конфликтующих утверждений"},
    {"number": 33, "id": "temporal_consistency", "name": "Временная согласованность", "purpose": "Учитывать даты, версии, устаревание данных и изменения условий.", "signals": ["врем", "дата", "верси", "актуаль", "temporal"], "output": "Временная шкала и сроки перепроверки"},
    {"number": 34, "id": "human_value_alignment", "name": "Согласование с целями человека", "purpose": "Проверять соответствие результата заявленным целям, ограничениям и согласию пользователя.", "signals": ["пользоват", "человек", "ценност", "соглас", "human"], "output": "Проверка соответствия целям и полномочиям"},
    {"number": 35, "id": "capability_gap_discovery", "name": "Обнаружение пробелов возможностей", "purpose": "Сопоставлять требуемые действия с реально доступными и проверенными возможностями.", "signals": ["возможност", "инструмент", "способност", "capabilit"], "output": "Матрица требуемых и доступных возможностей"},
    {"number": 36, "id": "experiment_portfolio", "name": "Портфель экспериментов", "purpose": "Ранжировать малые эксперименты по информативности, риску и обратимости.", "signals": ["эксперимент", "исслед", "прототип", "experiment"], "output": "Очередь безопасных экспериментов"},
    {"number": 37, "id": "verified_evolution_gate", "name": "Шлюз доказуемой эволюции", "purpose": "Сравнивать кандидатов с базовой версией и требовать регрессионные доказательства и человеческое одобрение.", "signals": ["улучш", "эволюц", "обнов", "deploy", "релиз"], "output": "Пакет доказательств и решение человека"},
]

class HorizonPlanIn(BaseModel):
    objective: str = Field(min_length=3, max_length=8000)
    context: str = Field(default="", max_length=12000)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    evidence: list[str] = Field(default_factory=list, max_length=30)
    stakes: Literal["low", "normal", "high", "critical"] = "normal"
    max_horizons: int = Field(default=20, ge=1, le=20)

def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()

def _build_handoff_pipeline() -> list[dict]:
    """Describe real existing VERSAL endpoints and their approval gates."""
    return [
        {
            "stage": 1, "id": "frame", "name": "Постановка и декомпозиция",
            "endpoint": "POST /v1/horizons/plan", "status": "available_now",
            "requires": "Цель, контекст и ограничения",
            "gate": "Без внешних вызовов; формируется план.",
        },
        {
            "stage": 2, "id": "research", "name": "Сбор исследовательских данных",
            "endpoint": "POST /v1/knowledge/research",
            "status": "available_on_explicit_request",
            "requires": "Исследовательский вопрос; настроенный провайдер веб-поиска",
            "gate": "Результат сохраняется как pending и требует решения человека.",
        },
        {
            "stage": 3, "id": "knowledge_approval", "name": "Проверка и одобрение знания",
            "endpoint": "POST /v1/knowledge/items/{item_id}/decision",
            "status": "human_gate",
            "requires": "ID исследовательской записи и решение approve/reject",
            "gate": "Неодобренные материалы не передаются в синтез из утверждённой базы.",
        },
        {
            "stage": 4, "id": "synthesis", "name": "Синтез через Mind Forge",
            "endpoint": "POST /v1/mind-forge/from-knowledge",
            "status": "available_after_approval",
            "requires": "Одобренные research_ids, session_id и вопрос",
            "gate": "Синтез и критика создают pending-предложение; память не меняется.",
        },
        {
            "stage": 5, "id": "proposal_review", "name": "Критика и решение по предложению",
            "endpoint": "POST /v1/mind-forge/items/{item_id}/critique then POST /v1/mind-forge/items/{item_id}/decision",
            "status": "human_gate",
            "requires": "ID предложения; отдельное решение человека",
            "gate": "Только одобренные предложения могут перейти в разрешённую память.",
        },
        {
            "stage": 6, "id": "evaluation", "name": "Оценка кандидата",
            "endpoint": "POST /v1/evolution/lab/council/review; record evidence at /v1/evolution/lab/experiments/{experiment_id}/result",
            "status": "available_on_explicit_request",
            "requires": "Кандидат, базовая версия и проверяемые тестовые случаи",
            "gate": "Оценки — эвристики/результаты тестов, не доказательство общего интеллекта.",
        },
        {
            "stage": 7, "id": "promotion", "name": "Шлюз выпуска",
            "endpoint": "POST /v1/evolution/engine/proposals/{proposal_id}/decision (separate release gate)",
            "status": "human_gate",
            "requires": "CI, регрессионные доказательства, обратимый план и решение человека",
            "gate": "Никакого автоматического изменения production.",
        },
    ]


def build_horizon_plan(body: HorizonPlanIn) -> dict:
    corpus = _normalize(" ".join([body.objective, body.context, *body.constraints]))
    ranked = []
    for item in HORIZONS:
        hits = [signal for signal in item["signals"] if signal in corpus]
        ranked.append((len(hits), item["number"], item, hits))
    # Every horizon remains visible in status; a plan selects the strongest matches,
    # while always including evidence, uncertainty, adversarial review and governance.
    ranked.sort(key=lambda row: (-row[0], row[1]))
    selected = [row for row in ranked if row[0] > 0][:body.max_horizons]
    mandatory_ids = {"uncertainty_topology", "adversarial_countermodel", "evidence_provenance", "verified_evolution_gate"}
    present = {row[2]["id"] for row in selected}
    for row in ranked:
        if row[2]["id"] in mandatory_ids and row[2]["id"] not in present and len(selected) < body.max_horizons:
            selected.append(row)
    if not selected:
        selected = ranked[:min(body.max_horizons, 8)]
    selected.sort(key=lambda row: row[1])
    work = [{
        "number": item["number"], "id": item["id"], "name": item["name"],
        "purpose": item["purpose"], "deliverable": item["output"],
        "match_signals": hits,
    } for _, _, item, hits in selected]
    gaps = []
    if not body.evidence:
        gaps.append("evidence_not_supplied")
    if not body.constraints:
        gaps.append("constraints_not_supplied")
    if body.stakes in {"high", "critical"}:
        gaps.append("independent_human_review_required")
    return {
        "engine": "VERSAL COGNITIVE HORIZONS",
        "version": "1.2.0",
        "scope": "18-37",
        "objective": body.objective.strip(),
        "selected_horizons": work,
        "selected_count": len(work),
        "all_horizons_count": len(HORIZONS),
        "uncertainty_register": gaps,
        "evidence_count": len(body.evidence),
        "execution_policy": {
            "provider_calls": 0, "memory_writes": False, "code_execution": False,
            "external_actions": False, "production_changes": False,
            "automatic_approval": False, "human_approval_required": True,
        },
        "limitations": [
            "Выбор горизонтов основан на прозрачном сопоставлении ключевых слов, а не на семантическом открытии новых знаний.",
            "Планирование не выполняет исследования, эксперименты, обучение моделей или проверку истинности.",
            "Статус доступности архитектуры не доказывает наличие сверхинтеллекта или сознания.",
        ],
        "handoff_pipeline": _build_handoff_pipeline(),
        "pipeline_execution": "plan_only",
        "next_step": "Выполнять этапы последовательно через указанные API; исследование, синтез, тестирование и выпуск запускаются отдельными явными действиями.",
    }

@router.get("/status", dependencies=[Depends(auth)])
def horizons_status():
    return {
        "engine": "VERSAL COGNITIVE HORIZONS", "version": "1.2.0",
        "status": "available", "scope": "18-37", "count": len(HORIZONS),
        "horizons": HORIZONS,
        "integration": {"api_routes_registered": True,
                        "handoff_pipeline_available": True,
                        "automatic_cross_module_execution": False,
                        "persisted_workflow_tracker": True,
                        "main_chat": False},
        "connected_modules": [
            {"id": "research_knowledge", "endpoint": "/v1/knowledge/research", "mode": "explicit_handoff"},
            {"id": "mind_forge", "endpoint": "/v1/mind-forge/research-cycle", "mode": "approved_knowledge_only"},
            {"id": "evolution_council", "endpoint": "/v1/evolution/lab/council/review", "mode": "explicit_handoff"},
            {"id": "evolution_gate", "endpoint": "/v1/evolution/engine/proposals/{proposal_id}/decision", "mode": "human_approval"},
        ],
        "execution_policy": {"provider_calls": 0, "memory_writes": False,
                             "code_execution": False, "production_changes": False,
                             "human_approval_required": True},
    }

@router.post("/plan", dependencies=[Depends(auth)])
def horizons_plan(body: HorizonPlanIn):
    return build_horizon_plan(body)
