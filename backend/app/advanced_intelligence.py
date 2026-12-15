"""Curated domain map and learning routes for VERSAL Advanced Intelligence.

This module defines a transparent knowledge taxonomy. It does not claim that
listed topics have already been researched or verified.
"""
from fastapi import APIRouter, Depends, HTTPException

from .security import auth

router = APIRouter(prefix="/v1/intelligence", tags=["advanced-intelligence"])

DOMAINS = [
    {
        "id": "future_discovery",
        "name": "Будущее и новые открытия",
        "description": "Научные открытия, перспективные технологии, сценарии будущего и проверка гипотез.",
        "topics": ["научный метод", "технологические тренды", "сценарное прогнозирование", "оценка гипотез", "новые открытия"],
        "related": ["artificial_intelligence", "engineering_technology", "robotics", "economics_finance"],
        "objectives": ["отличать доказательства от прогнозов", "оценивать неопределённость", "сравнивать конкурирующие сценарии"],
    },
    {
        "id": "robotics",
        "name": "Робототехника",
        "description": "Автономные роботы, мехатроника, сенсоры, управление и взаимодействие с человеком.",
        "topics": ["кинематика и динамика", "сенсоры и восприятие", "планирование движения", "системы управления", "безопасность роботов"],
        "related": ["engineering_technology", "artificial_intelligence", "programming", "brain_intelligence"],
        "objectives": ["понимать архитектуру робота", "проектировать безопасное управление", "оценивать качество восприятия и действий"],
    },
    {
        "id": "programming",
        "name": "Программирование",
        "description": "Языки, алгоритмы, архитектура ПО, базы данных, тестирование и безопасность.",
        "topics": ["алгоритмы и структуры данных", "Python и JavaScript", "API и распределённые системы", "базы данных", "тестирование и безопасность"],
        "related": ["artificial_intelligence", "robotics", "engineering_technology", "economics_finance"],
        "objectives": ["разбирать и проектировать алгоритмы", "создавать проверяемый код", "оценивать надёжность программных систем"],
    },
    {
        "id": "economics_finance",
        "name": "Экономика и финансы",
        "description": "Экономические системы, рынки, компании, финансы, риск и количественный анализ.",
        "topics": ["микроэкономика и макроэкономика", "финансовая отчётность", "рынки и торговля", "управление рисками", "статистика и эконометрика"],
        "related": ["future_discovery", "programming", "engineering_technology", "artificial_intelligence"],
        "objectives": ["читать экономические данные", "различать корреляцию и причинность", "строить сценарии с явными допущениями"],
    },
    {
        "id": "engineering_technology",
        "name": "Инженерия и технологии",
        "description": "Проектирование физических систем, материалов, электроники, энергетики и производства.",
        "topics": ["механика и материалы", "электроника", "энергетические системы", "CAD и прототипирование", "производственные процессы"],
        "related": ["robotics", "programming", "future_discovery", "artificial_intelligence"],
        "objectives": ["понимать инженерные компромиссы", "планировать испытания прототипов", "учитывать безопасность и жизненный цикл"],
    },
    {
        "id": "artificial_intelligence",
        "name": "Искусственный интеллект",
        "description": "Машинное обучение, нейросети, агенты, оценка моделей и безопасные ИИ-системы.",
        "topics": ["машинное обучение", "нейронные сети", "LLM и агенты", "поиск и RAG", "оценка качества и безопасность ИИ"],
        "related": ["brain_intelligence", "programming", "robotics", "future_discovery", "economics_finance"],
        "objectives": ["понимать ограничения моделей", "проектировать измеримые оценки", "создавать контролируемые ИИ-инструменты"],
    },
    {
        "id": "brain_intelligence",
        "name": "Мозг и интеллект",
        "description": "Нейронаука, когнитивная психология, память, обучение, внимание и принятие решений.",
        "topics": ["нейроанатомия", "память и обучение", "внимание и восприятие", "принятие решений", "когнитивные искажения"],
        "related": ["artificial_intelligence", "robotics", "future_discovery"],
        "objectives": ["различать научные модели и метафоры", "понимать механизмы обучения", "оценивать качество когнитивных экспериментов"],
    },
]

DOMAIN_BY_ID = {item["id"]: item for item in DOMAINS}

LEARNING_PATHS = [
    {
        "id": "intelligent-systems",
        "title": "Создание интеллектуальных систем",
        "domains": ["programming", "artificial_intelligence", "brain_intelligence"],
        "steps": [
            {"domain": "programming", "goal": "Освоить алгоритмы, API, базы данных и тестирование."},
            {"domain": "artificial_intelligence", "goal": "Изучить модели, поиск знаний, инструменты и оценку качества."},
            {"domain": "brain_intelligence", "goal": "Сопоставить вычислительные модели с научными знаниями о памяти и обучении."},
        ],
    },
    {
        "id": "autonomous-robotics",
        "title": "Автономная робототехника",
        "domains": ["engineering_technology", "programming", "artificial_intelligence", "robotics"],
        "steps": [
            {"domain": "engineering_technology", "goal": "Изучить механику, электронику и ограничения оборудования."},
            {"domain": "programming", "goal": "Реализовать управление, обмен данными и тестирование."},
            {"domain": "artificial_intelligence", "goal": "Добавить восприятие, планирование и оценку неопределённости."},
            {"domain": "robotics", "goal": "Объединить подсистемы и проверить безопасность робота."},
        ],
    },
    {
        "id": "technology-and-economy",
        "title": "Технологии, открытия и экономика",
        "domains": ["future_discovery", "engineering_technology", "programming", "economics_finance"],
        "steps": [
            {"domain": "future_discovery", "goal": "Формулировать гипотезы и отделять факты от прогнозов."},
            {"domain": "engineering_technology", "goal": "Оценивать техническую осуществимость."},
            {"domain": "programming", "goal": "Создавать модели и воспроизводимые расчёты."},
            {"domain": "economics_finance", "goal": "Оценивать стоимость, риски и экономические сценарии."},
        ],
    },
]

EVIDENCE_POLICY = {
    "required_source_metadata": ["title", "url", "publisher_or_author", "published_at", "accessed_at"],
    "preferred_evidence": ["primary research", "official documentation", "standards", "reproducible datasets"],
    "rules": [
        "Отделять установленный факт от интерпретации и гипотезы.",
        "Показывать дату источника и учитывать возможное устаревание.",
        "Не считать число источников гарантией достоверности.",
        "Сохранять происхождение утверждения и степень уверенности.",
        "Не выдавать непроверенную информацию за подтверждённое знание.",
    ],
}


def get_domain(domain_id: str):
    return DOMAIN_BY_ID.get(domain_id)


def get_learning_paths(domain_id: str | None = None):
    if domain_id is not None and domain_id not in DOMAIN_BY_ID:
        raise ValueError("unknown_domain")
    if domain_id is None:
        return LEARNING_PATHS
    return [path for path in LEARNING_PATHS if domain_id in path["domains"]]


def build_status():
    return {
        "name": "VERSAL ADVANCED INTELLIGENCE",
        "version": "0.1.0",
        "domains_count": len(DOMAINS),
        "learning_paths_count": len(LEARNING_PATHS),
        "capabilities": {
            "domain_taxonomy": True,
            "cross_domain_learning_paths": True,
            "evidence_policy": True,
            "live_research_ingestion": False,
            "verified_knowledge_storage": False,
            "automatic_model_training": False,
            "automatic_production_changes": False,
            "human_approval_required": True,
        },
        "next_stage": "Connect source-backed research, provenance records, review, and human-approved knowledge storage.",
    }


@router.get("/status", dependencies=[Depends(auth)])
def intelligence_status():
    return build_status()


@router.get("/domains", dependencies=[Depends(auth)])
def list_domains():
    return {"items": DOMAINS, "count": len(DOMAINS)}


@router.get("/domains/{domain_id}", dependencies=[Depends(auth)])
def domain_details(domain_id: str):
    domain = get_domain(domain_id)
    if domain is None:
        raise HTTPException(status_code=404, detail="Knowledge domain not found")
    return domain


@router.get("/paths", dependencies=[Depends(auth)])
def learning_paths(domain_id: str | None = None):
    try:
        items = get_learning_paths(domain_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Knowledge domain not found")
    return {"items": items, "count": len(items)}


@router.get("/evidence-policy", dependencies=[Depends(auth)])
def evidence_policy():
    return EVIDENCE_POLICY
