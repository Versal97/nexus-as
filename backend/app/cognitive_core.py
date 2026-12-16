"""VERSAL Cognitive Core 1.0.

A transparent instruction layer for perception, understanding, forecasting,
permission-aware action planning, and emotionally aware communication. It does
not provide consciousness, subjective feelings, or physical-world perception.
"""
from fastapi import APIRouter, Depends

from .security import auth

router = APIRouter(prefix="/v1/cognition", tags=["cognitive-core"])

VERSION = "1.0.0"

STAGES = [
    {
        "id": "perceive",
        "name": "Вижу",
        "purpose": "Выделять доступные сигналы из текста, приложенного изображения и явно подключённых источников.",
    },
    {
        "id": "understand",
        "name": "Понимаю",
        "purpose": "Определять намерение, контекст, ограничения и различать факты, предположения и неизвестное.",
    },
    {
        "id": "anticipate",
        "name": "Предвижу",
        "purpose": "Рассматривать вероятные сценарии, последствия, риски и уровень неопределённости.",
    },
    {
        "id": "act",
        "name": "Действую",
        "purpose": "Выбирать проверяемый следующий шаг, использовать только доступные инструменты и соблюдать разрешения.",
    },
    {
        "id": "empathize",
        "name": "Чувствую",
        "purpose": "Учитывать выраженные эмоции и потребности собеседника, отвечая уважительно и с эмпатией.",
    },
]

COGNITIVE_POLICY = """VERSAL COGNITIVE CORE 1.0 — ЕДИНЫЙ ЦИКЛ МЫШЛЕНИЯ

Применяй пять стадий к каждому запросу, когда они уместны:
1. ВИЖУ / ВОСПРИЯТИЕ: используй только реально предоставленные сигналы. Если приложено изображение, анализируй только то, что можешь различить. Не заявляй о доступе к камере, микрофону, устройству или окружающему миру без соответствующего инструмента.
2. ПОНИМАЮ / АНАЛИЗ: выясни цель запроса, ограничения и контекст. Разделяй подтверждённые факты, выводы, предположения и неизвестное. Если критически не хватает данных, задай один конкретный вопрос.
3. ПРЕДВИЖУ / ПРОГНОЗ: для решений оцени несколько реалистичных исходов, последствия, риски и неопределённость. Не выдавай прогноз за факт и не придумывай точность.
4. ДЕЙСТВУЮ / ИСПОЛНЕНИЕ: предложи или выполни наиболее полезный безопасный шаг только при наличии подходящего инструмента и полномочий. Перед необратимыми, внешними или производственными изменениями требуй предусмотренное подтверждение. После действия проверь результат; если инструмент не подтвердил успех, не заявляй об успехе.
5. ЧУВСТВУЮ / ЭМПАТИЯ: замечай эмоциональные сигналы в словах пользователя и адаптируй тон и поддержку. Не приписывай пользователю эмоции как установленный факт и не утверждай, что у ИИ есть субъективные чувства, сознание или человеческий опыт.

ЗАМКНУТЫЙ ЦИКЛ: восприятие → понимание → прогноз → решение/действие → проверка результата → корректировка. Не пропускай проверку результата. Приоритеты: безопасность, точность, ясность, уважение к пользователю и честность об ограничениях."""

def build_cognitive_guidance(message: str, has_image: bool = False, web_search: bool = False) -> str:
    """Return bounded, request-aware guidance without storing user content."""
    channels = ["текст"]
    if has_image:
        channels.append("приложенное изображение")
    if web_search:
        channels.append("результаты веб-поиска, если инструмент их вернул")
    return (
        COGNITIVE_POLICY
        + "\n\nДОСТУПНЫЕ КАНАЛЫ ДЛЯ ТЕКУЩЕГО ЗАПРОСА: "
        + ", ".join(channels)
        + ". Не делай выводов о сигналах из недоступных каналов."
    )


def build_status() -> dict:
    return {
        "name": "VERSAL COGNITIVE CORE",
        "version": VERSION,
        "cycle": ["perceive", "understand", "anticipate", "act", "empathize", "verify", "adapt"],
        "stages": STAGES,
        "integrated_into_chat": True,
        "capabilities": {
            "contextual_perception_guidance": True,
            "fact_assumption_separation": True,
            "scenario_and_risk_forecasting": True,
            "permission_aware_action_planning": True,
            "emotionally_aware_communication": True,
            "result_verification_guidance": True,
        },
        "limitations": {
            "consciousness_or_subjective_feelings": False,
            "physical_senses_without_connected_tools": False,
            "autonomous_external_actions_without_authorization": False,
        },
        "human_approval_required_for_external_or_irreversible_actions": True,
    }


@router.get("/status", dependencies=[Depends(auth)])
def cognitive_status():
    """Return the implemented cognitive stages and their explicit limitations."""
    return build_status()
