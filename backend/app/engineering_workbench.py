"""Deterministic engineering design workbench for VERSAL.

Turns a bounded problem statement into an auditable implementation plan.
This module does not execute code, call providers, or mutate production systems.
"""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from .security import auth

router = APIRouter(prefix="/v1/engineering", tags=["engineering-workbench"])

MAX_ITEMS = 12


class EngineeringDesignIn(BaseModel):
    problem: str = Field(min_length=20, max_length=4000)
    objectives: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    constraints: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    risk_tolerance: Literal["low", "normal", "high"] = "normal"

    @field_validator("problem")
    @classmethod
    def clean_problem(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 20:
            raise ValueError("Опишите инженерную задачу подробнее (не менее 20 символов).")
        return value

    @field_validator("objectives", "constraints")
    @classmethod
    def clean_items(cls, values: list[str]) -> list[str]:
        cleaned = []
        seen = set()
        for item in values:
            item = item.strip()
            if not item or len(item) > 500:
                raise ValueError("Каждый пункт должен содержать от 1 до 500 символов.")
            key = item.casefold()
            if key not in seen:
                cleaned.append(item)
                seen.add(key)
        return cleaned


def _risk_register(problem: str, constraints: list[str], tolerance: str) -> list[dict]:
    text = " ".join([problem, *constraints]).casefold()
    patterns = [
        ("security", ("auth", "token", "токен", "ключ", "авторизац", "аутентификац", "секрет", "парол", "доступ", "безопас")),
        ("data_integrity", ("база", "данных", "миграц", "удален", "сохран")),
        ("availability", ("деплой", "продакш", "сервер", "доступност", "отказ")),
        ("privacy", ("персональ", "личн", "приват", "пользователь")),
        ("cost", ("стоим", "бюджет", "оплат", "токен", "расход")),
        ("performance", ("скорост", "нагруз", "производитель", "масштаб")),
    ]
    risks = []
    for category, terms in patterns:
        if any(term in text for term in terms):
            risks.append({
                "category": category,
                "severity": "high" if category in {"security", "data_integrity", "privacy"} else "medium",
                "mitigation": {
                    "security": "Проверить авторизацию, границы доступа и отсутствие секретов в логах.",
                    "data_integrity": "Проверить миграции на копии данных; предусмотреть резервную копию и откат.",
                    "availability": "Использовать health-check, постепенное развертывание и проверку отката.",
                    "privacy": "Минимизировать собираемые данные, сроки хранения и доступ к ним.",
                    "cost": "Установить лимиты, бюджетные предупреждения и учёт расходов до запуска.",
                    "performance": "Проверить нагрузочный профиль и определить измеримые SLO.",
                }[category],
            })
    if not risks:
        risks.append({
            "category": "requirements_and_validation",
            "severity": "medium" if tolerance == "low" else "low",
            "mitigation": "Подтвердить требования, проверить крайние случаи и зафиксировать критерии приёмки.",
        })
    return risks


def build_engineering_design(body: EngineeringDesignIn) -> dict:
    objectives = body.objectives or [
        "Реализовать требуемое поведение без нарушения существующих контрактов.",
        "Подтвердить результат автоматическими проверками и ручным приёмочным сценарием.",
    ]
    constraints = body.constraints or [
        "Сохранить совместимость существующих API и пользовательского интерфейса.",
        "Не раскрывать секреты и не выполнять необратимые действия без отдельного подтверждения.",
    ]
    phases = [
        {
            "id": "requirements",
            "title": "Уточнение требований",
            "tasks": [
                "Зафиксировать входные данные, ожидаемый результат и границы задачи.",
                "Проверить текущую реализацию и зависимости до внесения изменений.",
            ],
            "exit_criteria": ["Требования измеримы", "Ограничения и допущения записаны"],
        },
        {
            "id": "design",
            "title": "Проектирование",
            "tasks": [
                "Определить минимальное изменение архитектуры и контракты компонентов.",
                "Описать обработку ошибок, граничные случаи и план отката.",
            ],
            "exit_criteria": ["Интерфейсы определены", "Риски имеют меры снижения"],
        },
        {
            "id": "implementation",
            "title": "Реализация",
            "tasks": [
                "Внести минимальные изолированные изменения.",
                "Добавить тесты для штатных, ошибочных и граничных сценариев.",
            ],
            "exit_criteria": ["Изменения покрыты целевыми тестами", "Нет непредусмотренных изменений"],
        },
        {
            "id": "verification",
            "title": "Проверка и выпуск",
            "tasks": [
                "Запустить синтаксические проверки, модульные тесты и контрактные проверки.",
                "Проверить логи, health-check и фактическую версию после развертывания.",
            ],
            "exit_criteria": ["Все обязательные проверки зелёные", "Развёрнутая версия совпадает с проверенным коммитом"],
        },
    ]
    acceptance = [
        {"id": f"AC-{i + 1}", "criterion": item, "verification": "Проверка результата и фиксация доказательства"}
        for i, item in enumerate(objectives)
    ]
    acceptance.extend([
        {"id": "AC-SAFE-1", "criterion": "Нет утечки секретов, несанкционированных действий или небезопасного исполнения входных данных.", "verification": "Тесты безопасности и ревизия изменений"},
        {"id": "AC-REG-1", "criterion": "Существующие критические сценарии не регрессировали.", "verification": "Полный набор релевантных регрессионных тестов"},
    ])
    return {
        "engine": "VERSAL ENGINEERING WORKBENCH",
        "version": "1.0.0",
        "status": "plan_generated",
        "problem": body.problem,
        "objectives": objectives,
        "constraints": constraints,
        "risk_tolerance": body.risk_tolerance,
        "phases": phases,
        "risk_register": _risk_register(body.problem, constraints, body.risk_tolerance),
        "acceptance_criteria": acceptance,
        "governance": {
            "provider_requests": 0,
            "code_execution": False,
            "external_side_effects": False,
            "production_changes": False,
            "human_approval_required_for": ["production_deploy", "data_migration", "credential_changes", "paid_operations"],
        },
        "limitations": [
            "План строится по тексту запроса и эвристикам; он не заменяет анализ исходного кода и предметную экспертизу.",
            "Указанные риски являются предварительными и требуют проверки инженером.",
            "Генерация плана не означает, что задача реализована или проверена.",
        ],
    }


@router.get("/status", dependencies=[Depends(auth)])
def engineering_status():
    return {
        "engine": "VERSAL ENGINEERING WORKBENCH",
        "version": "1.0.0",
        "status": "available",
        "capabilities": ["problem_decomposition", "constraints_register", "risk_register", "acceptance_criteria"],
        "limits": {"max_problem_chars": 4000, "max_items": MAX_ITEMS, "max_item_chars": 500},
        "provider_required": False,
        "execution": {"code": False, "external_actions": False, "production_writes": False},
    }


@router.post("/design", dependencies=[Depends(auth)])
def engineering_design(body: EngineeringDesignIn):
    return build_engineering_design(body)
