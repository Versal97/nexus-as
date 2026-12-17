"""Unified, evidence-backed index of VERSAL intelligence subsystems.

The overview reports registered API routes, not consciousness or proof that
external providers are configured. Each subsystem remains independently bounded.
"""
from fastapi import APIRouter, Depends

from .security import auth

router = APIRouter(prefix="/v1/intelligence", tags=["intelligence-hub"])

SUBSYSTEMS = [
    {
        "id": "metacognition",
        "name": "Метаинтеллект и самоанализ",
        "routes": ["/v1/self-analysis/report", "/v1/evolution/recursive/report"],
        "purpose": "Анализ возможностей, пробелов и проверяемых направлений улучшения.",
        "limitation": "Анализ не меняет модель и не доказывает самостоятельное обучение весов.",
    },
    {
        "id": "causal_reasoning",
        "name": "Причинное и математическое мышление",
        "routes": ["/v1/reasoning/calculate", "/v1/cognition/status", "/v1/world-model/causal-hypotheses/{relation_id}/evaluations"],
        "purpose": "Безопасные вычисления, проверка предположений и журнал оценки причинных гипотез с учётом альтернатив и смешивающих факторов.",
        "limitation": "Оценки причинных гипотез сохраняют проверенные свидетельства, но не доказывают причинность; наблюдательные данные не исключают скрытые смешивающие факторы.",
    },
    {
        "id": "forecasting",
        "name": "Сценарии и предвидение",
        "routes": ["/v1/scientific-lab/simulate", "/v1/consciousness/forecasts/calibration/report", "/v1/consciousness/forecasts/{forecast_id}/causal-hypotheses", "/v1/consciousness/forecasts/{forecast_id}/causal-hypotheses/{relation_id}"],
        "purpose": "Сравнение сценариев, чувствительности и неопределённости; привязка прогнозов к причинным гипотезам и описательная оценка owner-assessed результатов.",
        "limitation": "Сводка использует оценки владельца и не подтверждает независимую точность, калибровку вероятностей, причинность или изменение весов модели.",
    },
    {
        "id": "scientific_research",
        "name": "Научное исследование",
        "routes": ["/v1/knowledge/research", "/v1/knowledge/autonomous-research"],
        "purpose": "Исследование с источниками и сохранением материалов на проверку.",
        "limitation": "Внешние источники требуют критической оценки; сохранение в память требует одобрения.",
    },
    {
        "id": "persistent_knowledge",
        "name": "Глубокая память и знания",
        "routes": ["/v1/knowledge/research", "/v1/knowledge/items/{item_id}/decision"],
        "purpose": "Сохранение одобренных исследований и контекста сессии.",
        "limitation": "Неодобренные материалы не становятся подтверждёнными знаниями.",
    },
    {
        "id": "multi_perspective",
        "name": "Коллективный анализ",
        "routes": ["/v1/cognitive/council", "/v1/cognitive/council/status"],
        "purpose": "Анализ задачи с нескольких критических ролей и синтез выводов.",
        "limitation": "Роли используют настроенную модель и не являются независимыми экспертами.",
    },
    {
        "id": "perception",
        "name": "Зрение и восприятие",
        "routes": ["/v1/vision/observe"],
        "purpose": "Анализ предоставленных изображений и кадров камеры по запросу.",
        "limitation": "Нет непрерывного восприятия мира без активного подключения сенсоров.",
    },
    {
        "id": "strategic_planning",
        "name": "Стратегическое планирование",
        "routes": ["/v1/agent/plan", "/v1/brain/tasks"],
        "purpose": "Разбиение целей на этапы и учёт результатов выполнения.",
        "limitation": "Незапущенные шаги не считаются выполненными; внешние действия ограничены.",
    },
    {
        "id": "controlled_learning",
        "name": "Контролируемое самообучение",
        "routes": ["/v1/learning/overview", "/v1/evolution/status"],
        "purpose": "Оценка обратной связи, эксперименты и предложения улучшений.",
        "limitation": "Автоматическое изменение весов модели не заявляется; production-изменения требуют проверки и одобрения.",
    },
    {
        "id": "critical_verification",
        "name": "Критическая проверка",
        "routes": ["/v1/knowledge/audits", "/v1/cognition/status"],
        "purpose": "Поиск противоречий, пробелов в доказательствах и неопределённости.",
        "limitation": "Автоматическая проверка не заменяет первоисточники и человеческую экспертизу.",
    },
    {
        "id": "creative_synthesis",
        "name": "Созидательный синтез",
        "routes": ["/v1/mind-forge/research-cycle"],
        "purpose": "Синтез одобренных материалов в новые предложения и гипотезы.",
        "limitation": "Новые предложения остаются на проверке и не исполняют сгенерированный код.",
    },
    {
        "id": "unified_cognition",
        "name": "Единый когнитивный цикл",
        "routes": ["/v1/cognition/status", "/v1/chat"],
        "purpose": "Объединение восприятия, понимания, прогнозирования, действия, эмпатии и проверки в диалоговом протоколе.",
        "limitation": "Это программная архитектура вокруг модели, а не сознание или субъективные чувства.",
    },
    {
        "id": "functional_self_model",
        "name": "Функциональная модель самосознания",
        "routes": ["/v1/consciousness/state", "/v1/consciousness/experiences", "/v1/consciousness/goals", "/v1/consciousness/analyze", "/v1/consciousness/analyses", "/v1/consciousness/forecast", "/v1/consciousness/forecasts", "/v1/consciousness/timeline", "/v1/consciousness/forecasts/{forecast_id}/evaluate", "/v1/consciousness/goals/{goal_id}", "/v1/self-awareness/status", "/v1/self-awareness/benchmark/live"],
        "purpose": "Устойчивая модель состояния, целей, записей опыта и непрерывности между диалогами; live-аудит восьми функциональных инвариантов.",
        "limitation": "Live-аудит проверяет структуру и целостность записей; это не доказывает субъективное сознание, чувства или истинность пользовательских записей.",
    },
]


def build_intelligence_overview(route_paths):
    """Report only route-backed availability; never infer provider health."""
    available_routes = set(route_paths)
    items = []
    for subsystem in SUBSYSTEMS:
        required = subsystem["routes"]
        present = [path for path in required if path in available_routes]
        missing = [path for path in required if path not in available_routes]
        items.append({
            "id": subsystem["id"],
            "name": subsystem["name"],
            "purpose": subsystem["purpose"],
            "status": "available" if not missing else ("partial" if present else "not_registered"),
            "registered_routes": present,
            "missing_routes": missing,
            "limitation": subsystem["limitation"],
        })
    return {
        "name": "VERSAL INTELLIGENCE 3.0",
        "version": "3.0.0",
        "integration": "unified_chat_protocol_and_existing_specialist_modules",
        "count": len(items),
        "available": sum(item["status"] == "available" for item in items),
        "partial": sum(item["status"] == "partial" for item in items),
        "items": items,
        "safety": {
            "automatic_model_weight_training": False,
            "unreviewed_knowledge_promotion": False,
            "unapproved_production_changes": False,
            "external_actions_without_authorization": False,
        },
        "note": "Статус показывает наличие API-маршрутов, а не гарантирует доступность внешнего провайдера или качество каждого результата.",
    }


@router.get("/overview", dependencies=[Depends(auth)])
def intelligence_overview():
    from .main import app
    return build_intelligence_overview(app.openapi().get("paths", {}).keys())
