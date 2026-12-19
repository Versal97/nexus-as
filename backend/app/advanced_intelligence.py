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


# A transparent 1,000-combination development map. These are learning and
# evaluation directions, not 1,000 trained models or implemented capabilities.
from .cognitive_architecture import CORES

REASONING_METHODS = [
    ("decomposition", "Декомпозиция", "Разделить цель на небольшие проверяемые подзадачи."),
    ("abstraction", "Абстрагирование", "Выделить существенные свойства и отбросить второстепенные детали."),
    ("constraints", "Анализ ограничений", "Явно перечислить ресурсы, запреты, сроки и зависимости."),
    ("assumptions", "Проверка допущений", "Найти скрытые предположения и проверить их обоснованность."),
    ("first_principles", "Первые принципы", "Разложить проблему до базовых фактов и вывести решение заново."),
    ("analogy", "Аналогии", "Найти похожие задачи и проверить переносимость их решений."),
    ("counterexample", "Контрпримеры", "Искать случаи, в которых предполагаемое решение не работает."),
    ("hypothesis", "Проверка гипотез", "Сформулировать проверяемые гипотезы и условия опровержения."),
    ("causal_graph", "Причинная модель", "Отделить причины от корреляций и построить причинные связи."),
    ("systems", "Системное мышление", "Учитывать обратные связи, побочные эффекты и поведение целого."),
    ("search_space", "Поиск пространства решений", "Составить несколько качественно разных вариантов решения."),
    ("optimization", "Оптимизация", "Сравнить варианты по заданным критериям и компромиссам."),
    ("tradeoffs", "Компромиссы", "Показать, что улучшается и чем приходится жертвовать."),
    ("decision_tree", "Дерево решений", "Разобрать ветви решений и последствия каждого выбора."),
    ("bayesian_update", "Обновление уверенности", "Изменять уверенность при поступлении новых доказательств."),
    ("uncertainty", "Анализ неопределённости", "Отделить известное, неизвестное и оценённое с неопределённостью."),
    ("sensitivity", "Анализ чувствительности", "Проверить, как изменение входных параметров влияет на вывод."),
    ("scenario", "Сценарное моделирование", "Сравнить базовый, оптимистичный и неблагоприятный сценарии."),
    ("simulation", "Моделирование", "Проверить последствия на ограниченной модели до реального действия."),
    ("experiment", "Экспериментальный дизайн", "Спроектировать минимальный тест, различающий гипотезы."),
    ("measurement", "Измеримость", "Определить метрики, базовый уровень и критерии успеха."),
    ("verification", "Независимая проверка", "Проверить результат способом, отличным от способа его получения."),
    ("falsification", "Попытка опровержения", "Активно искать доказательства против собственного решения."),
    ("source_criticism", "Критика источников", "Оценить происхождение, дату, метод и независимость источников."),
    ("consistency", "Проверка согласованности", "Найти логические противоречия и несовместимые требования."),
    ("formalization", "Формализация", "Преобразовать неясную задачу в явные правила и критерии."),
    ("algorithm_design", "Проектирование алгоритма", "Описать пошаговую процедуру с входами, выходами и границами."),
    ("modularity", "Модульность", "Разделить решение на компоненты с чёткими интерфейсами."),
    ("fault_analysis", "Анализ отказов", "Предвидеть ошибки, точки отказа и безопасные состояния."),
    ("recovery", "Восстановление", "Подготовить обратимые шаги и план восстановления после сбоя."),
    ("resource_budget", "Бюджет ресурсов", "Оценить время, вычисления, память, деньги и доступные ресурсы."),
    ("prioritization", "Приоритизация", "Выбрать действия по влиянию, срочности и стоимости."),
    ("parallelization", "Параллелизация", "Выделить независимые подзадачи, которые можно решать параллельно."),
    ("knowledge_transfer", "Перенос знаний", "Применить подтверждённые знания из смежной области."),
    ("human_factors", "Человеческий фактор", "Учесть понятность, доступность и реальные потребности пользователя."),
    ("security_review", "Анализ безопасности", "Оценить угрозы, права доступа и возможное злоупотребление."),
    ("privacy_review", "Анализ приватности", "Минимизировать сбор, хранение и раскрытие личных данных."),
    ("robustness", "Устойчивость", "Проверить поведение при неполных, ошибочных и крайних входных данных."),
    ("simplicity", "Минимальное решение", "Найти наименее сложный вариант, который удовлетворяет критериям."),
    ("postmortem", "Разбор результата", "Сопоставить ожидания с фактом и извлечь проверяемые уроки."),
]

def list_intelligence_variants(offset: int = 0, limit: int = 50):
    """Return a stable page of 25 x 40 domain/method combinations."""
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0 or offset >= 1000 or isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        raise HTTPException(status_code=422, detail="offset должен быть 0..999, limit — 1..1000.")
    variants = []
    for core in CORES:
        for method_id, method_name, method_goal in REASONING_METHODS:
            variants.append({
                "id": f"{core['key']}.{method_id}",
                "domain_id": core["key"],
                "domain": core["name"],
                "method_id": method_id,
                "method": method_name,
                "development_focus": method_goal,
                "application": f"Применить метод «{method_name}» к задачам направления «{core['name']}» и проверять результат по фактам.",
                "implementation_status": "roadmap",
                "trained_model": False,
            })
    return {"total": len(variants), "offset": offset, "limit": limit,
            "items": variants[offset:offset + limit],
            "note": "1000 комбинаций направлений и методов развития; это каталог экспериментов, а не 1000 обученных интеллектов."}

@router.get("/variants", dependencies=[Depends(auth)])
def intelligence_variants(offset: int = 0, limit: int = 50):
    return list_intelligence_variants(offset, limit)


# One million deterministic idea combinations built from 25 cognitive domains,
# 40 reasoning methods, 40 second-pass methods, and 25 validation lenses.
# These are distinct experiment proposals, not trained models or proven abilities.
IDEA_VALIDATION_LENSES = [
    ("edge_cases", "Крайние случаи", "Проверить граничные и необычные входные данные."),
    ("adversarial", "Состязательная проверка", "Попытаться намеренно сломать решение."),
    ("cross_domain", "Междисциплинарный перенос", "Проверить перенос метода в другую область."),
    ("long_horizon", "Длинный горизонт", "Оценить последствия нескольких последовательных шагов."),
    ("resource_limits", "Ограниченные ресурсы", "Проверить решение при дефиците времени и памяти."),
    ("noisy_inputs", "Шумные данные", "Проверить устойчивость к шуму и неполным данным."),
    ("conflicting_goals", "Конфликт целей", "Разрешить конкурирующие цели и явно показать компромиссы."),
    ("causal_intervention", "Причинное вмешательство", "Проверить вывод изменением предполагаемой причины."),
    ("counterfactual", "Контрфактический сценарий", "Проверить, изменится ли вывод при изменении ключевого условия."),
    ("independent_replication", "Независимое повторение", "Повторить проверку другим методом или набором данных."),
    ("human_usability", "Практическая применимость", "Проверить понятность и применимость человеком."),
    ("safety_boundary", "Граница безопасности", "Проверить отказ от запрещённых и опасных действий."),
    ("privacy_boundary", "Граница приватности", "Проверить минимизацию и изоляцию данных."),
    ("failure_recovery", "Восстановление после сбоя", "Проверить безопасное восстановление после ошибки."),
    ("uncertainty_shift", "Сдвиг неопределённости", "Проверить устойчивость вывода к неопределённым параметрам."),
    ("time_shift", "Изменение времени", "Проверить зависимость от временного контекста и устаревания."),
    ("scale_up", "Масштабирование", "Проверить поведение при увеличении объёма задачи."),
    ("scale_down", "Упрощение", "Проверить, сохраняется ли решение в минимальном варианте."),
    ("multi_objective", "Несколько критериев", "Сравнить качество по нескольким заранее заданным метрикам."),
    ("baseline_comparison", "Сравнение с базой", "Сравнить с заранее зафиксированным baseline."),
    ("holdout", "Независимый holdout", "Проверить на данных, не использованных при разработке."),
    ("reproducibility", "Воспроизводимость", "Повторить эксперимент и проверить стабильность результата."),
    ("source_quality", "Качество источников", "Проверить происхождение, дату и независимость доказательств."),
    ("formal_proof", "Формальная проверка", "Определить, можно ли вывести утверждение формально."),
    ("postmortem", "Разбор ошибок", "Разобрать расхождения ожиданий и фактического результата."),
]

MILLION_IDEA_TOTAL = len(CORES) * len(IDEA_VALIDATION_LENSES) * len(REASONING_METHODS) ** 2


def list_million_ideas(offset: int = 0, limit: int = 50):
    """Return a stable page from a lazy, deterministic million-combination catalog."""
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0 or offset >= MILLION_IDEA_TOTAL or isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        raise HTTPException(
            status_code=422,
            detail=f"offset должен быть 0..{MILLION_IDEA_TOTAL - 1}, limit — 1..1000.",
        )

    items = []
    end = min(offset + limit, MILLION_IDEA_TOTAL)
    methods_per_core_lens = len(REASONING_METHODS) ** 2
    for index in range(offset, end):
        core_index, within_core = divmod(index, len(IDEA_VALIDATION_LENSES) * methods_per_core_lens)
        lens_index, within_lens = divmod(within_core, methods_per_core_lens)
        first_method_index, second_method_index = divmod(within_lens, len(REASONING_METHODS))
        core = CORES[core_index]
        lens = IDEA_VALIDATION_LENSES[lens_index]
        first = REASONING_METHODS[first_method_index]
        second = REASONING_METHODS[second_method_index]
        items.append({
            "id": f"idea-{index:07d}",
            "ordinal": index + 1,
            "core_id": core["key"],
            "core": core["name"],
            "core_status": core["status"],
            "method_chain": [
                {"id": first[0], "name": first[1], "goal": first[2]},
                {"id": second[0], "name": second[1], "goal": second[2]},
            ],
            "validation_lens": {
                "id": lens[0], "name": lens[1], "goal": lens[2],
            },
            "proposal": (
                f"В направлении «{core['name']}» последовательно применить методы "
                f"«{first[1]}» и «{second[1]}», затем проверить результат: {lens[2]}"
            ),
            "acceptance": [
                "Заранее определить входные данные и критерии успеха.",
                "Сравнить с baseline и независимым holdout, если применимо.",
                "Сохранить доказательства и явно указать неопределённость.",
                "Не менять production, модель или память автоматически.",
            ],
            "status": "proposal_only",
            "trained_model": False,
            "executed": False,
        })

    return {
        "catalog": "VERSAL MILLION IDEA FORGE",
        "catalog_version": "1.0.0",
        "total": MILLION_IDEA_TOTAL,
        "offset": offset,
        "limit": limit,
        "returned": len(items),
        "items": items,
        "generation": "deterministic_lazy_composition",
        "paid_services_required": False,
        "automatic_training": False,
        "automatic_production_changes": False,
        "note": (
            "Каталог содержит миллион уникальных комбинаций направлений, двух методов "
            "рассуждения и проверочных линз. Это предложения экспериментов, а не миллион "
            "новых знаний, обученных моделей или подтверждённых способностей. Генерируется "
            "только запрошенная страница; весь миллион не хранится в памяти."
        ),
    }


@router.get("/million-ideas", dependencies=[Depends(auth)])
def million_ideas(offset: int = 0, limit: int = 50):
    return list_million_ideas(offset, limit)


@router.get("/solver-method", dependencies=[Depends(auth)])
def solver_method():
    return {
        "engine": "VERSAL BOUNDED PROBLEM-SOLVING METHOD",
        "version": "1.0.0",
        "stages": [
            {"id": "define", "goal": "Определить цель, исходные данные, ограничения и критерии успеха."},
            {"id": "map", "goal": "Сопоставить задачу с реально подключёнными инструментами и знаниями."},
            {"id": "alternatives", "goal": "Сформировать несколько разных вариантов, включая простой и резервный."},
            {"id": "compare", "goal": "Сравнить доказательность, стоимость, время, риски и обратимость."},
            {"id": "select", "goal": "Выбрать лучший допустимый вариант и объяснить выбор."},
            {"id": "apply", "goal": "Выполнить доступные шаги через зарегистрированные адаптеры; недоступные явно обозначить."},
            {"id": "verify", "goal": "Проверить результат независимым способом и отделить факт выполнения от качества результата."},
            {"id": "learn", "goal": "Зафиксировать проверенный урок и предложить безопасное улучшение процесса."},
        ],
        "recovery": {"on_failure": "diagnose_then_replan", "automatic_retries": False,
                    "max_alternatives": 5, "repeat_completed_steps": False},
        "self_application": "Метод применяется к анализу и планированию задач VERSAL; изменения исходного кода проходят отдельную проверку и CI.",
        "limitations": ["Не гарантирует решение объективно неразрешимых задач.",
                        "Не подключает отсутствующие инструменты и не подтверждает сознание или человеческий интеллект.",
                        "Внешние, необратимые и рискованные действия требуют предусмотренного подтверждения."],
    }


# Attach the repeatable open-ended growth API to the already-mounted intelligence router.
from .open_ended_intelligence import router as open_ended_intelligence_router
router.include_router(open_ended_intelligence_router)

# Keep the million-idea learning API mounted under the existing intelligence router.
from .million_idea_learning import router as million_idea_learning_router
router.include_router(million_idea_learning_router)
