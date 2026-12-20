"""VERSAL 25-domain cognitive architecture registry and bounded task router.

This is an honest capability catalog and deterministic routing hint layer. It does
not create 25 independent models, claim that planned domains are implemented, call
paid providers, execute tools, or mutate production state.
"""
import re

MAX_TASK_CHARS = 8000
MAX_SELECTED_CORES = 8

# English stems supplement the Russian registry keywords. These remain
# deterministic routing hints, not semantic classification or confidence.
ENGLISH_ROUTING_KEYWORDS = {
    "foundational_intelligence": ["reason", "reasoning", "logic", "analyz"],
    "memory_knowledge": ["memory", "remember", "knowledge", "context"],
    "metacognition": ["self-review", "reflection", "quality", "inspect"],
    "learning": ["learn", "improv", "feedback", "develop"],
    "planning": ["plan", "step", "priority", "deadline", "schedule"],
    "causal_reasoning": ["cause", "effect", "why", "impact", "correlation"],
    "world_model": ["world model", "environment", "event", "object", "relation"],
    "research": ["research", "study", "source", "verify", "investigate"],
    "software_engineering": ["code", "software", "debug", "bug", "program", "test"],
    "safe_self_improvement": ["self-improv", "refactor", "candidate", "rollback"],
    "task_execution": ["execute", "execution", "perform", "autonomous", "action"],
    "tool_intelligence": ["tool", "integration", "api", "service", "connect"],
    "web_research": ["internet", "browser", "website", "web page", "web search"],
    "multimodality": ["image", "picture", "voice", "audio", "video", "document"],
    "communication": ["communication", "dialogue", "answer", "language", "explain"],
    "user_adaptation": ["preference", "style", "adaptation", "personaliz", "user"],
    "safety": ["safety", "risk", "threat", "secret", "permission"],
    "governance": ["control", "approval", "policy", "audit", "rule"],
    "mathematics": ["math", "formula", "equation", "calculat", "statistics"],
    "creativity": ["creative", "idea", "design", "scenario", "invent"],
    "science_engineering": ["science", "experiment", "engineering", "hypothesis", "laboratory"],
    "strategy": ["strategy", "economic", "budget", "market", "forecast"],
    "multi_agent": ["agent", "team", "council", "roles", "multi-agent"],
    "reliable_autonomy": ["reliable", "retry", "recovery", "failure", "idempotent"],
    "frontier_architecture": ["frontier", "architecture", "synthesis", "unified core", "superintelligence"],
}

CORES = [
    {"id": 1, "key": "foundational_intelligence", "name": "Фундаментальный интеллект", "status": "partial", "modules": ["cognitive_core", "cognitive_engine"], "keywords": ["интеллект", "рассуждение", "логика", "задача", "анализ"]},
    {"id": 2, "key": "memory_knowledge", "name": "Память и знания", "status": "integrated", "modules": ["hypermemory", "companion_memory", "knowledge_auditor"], "keywords": ["память", "запомни", "воспомин", "знани", "контекст"]},
    {"id": 3, "key": "metacognition", "name": "Самоанализ и метапознание", "status": "integrated", "modules": ["meta_observer", "meta_architecture"], "keywords": ["самоанализ", "метапозн", "рефлек", "ошиб", "качество"]},
    {"id": 4, "key": "learning", "name": "Обучение и развитие", "status": "partial", "modules": ["learning_evaluation", "meta_learning"], "keywords": ["обуч", "улучш", "обратная связь", "развит"]},
    {"id": 5, "key": "planning", "name": "Планирование", "status": "integrated", "modules": ["agent_orchestrator", "living_brain"], "keywords": ["план", "этап", "приоритет", "распредел", "срок"]},
    {"id": 6, "key": "causal_reasoning", "name": "Причинно-следственный интеллект", "status": "partial", "modules": ["world_model", "causal_evaluation"], "keywords": ["причин", "следств", "почему", "влия", "корреляц"]},
    {"id": 7, "key": "world_model", "name": "Модель мира", "status": "partial", "modules": ["world_model", "world_facts"], "keywords": ["мир", "среда", "событи", "объект", "связ"]},
    {"id": 8, "key": "research", "name": "Исследовательский интеллект", "status": "partial", "modules": ["research", "reasoning_lab", "knowledge_auditor"], "keywords": ["исслед", "изуч", "источник", "провер", "найди"]},
    {"id": 9, "key": "software_engineering", "name": "Программная инженерия", "status": "partial", "modules": ["agent_orchestrator", "project_workspaces"], "keywords": ["код", "программ", "разработ", "ошибка", "тест"]},
    {"id": 10, "key": "safe_self_improvement", "name": "Самосовершенствование кода", "status": "partial", "modules": ["isolated_candidate_lab", "companion_self_audit"], "keywords": ["самоулучш", "самоизмен", "рефактор", "кандидат", "откат"]},
    {"id": 11, "key": "task_execution", "name": "Автономное выполнение", "status": "partial", "modules": ["agent_orchestrator", "agent_execution"], "keywords": ["выполн", "запуст", "исполн", "автоном", "действ"]},
    {"id": 12, "key": "tool_intelligence", "name": "Инструментальный интеллект", "status": "partial", "modules": ["agent_orchestrator", "model_hub"], "keywords": ["инструмент", "интеграц", "api", "сервис", "подключ"]},
    {"id": 13, "key": "web_research", "name": "Интернет и браузер", "status": "partial", "modules": ["research", "read_only_web_search"], "keywords": ["интернет", "браузер", "сайт", "веб", "страниц"]},
    {"id": 14, "key": "multimodality", "name": "Мультимодальность", "status": "partial", "modules": ["image_analysis", "audio_speech", "document_analysis"], "keywords": ["изображ", "картин", "голос", "аудио", "видео", "документ"]},
    {"id": 15, "key": "communication", "name": "Язык и коммуникация", "status": "integrated", "modules": ["companion_cycle", "dialogue_intelligence"], "keywords": ["общен", "диалог", "ответ", "язык", "объясн"]},
    {"id": 16, "key": "user_adaptation", "name": "Пользовательская адаптация", "status": "partial", "modules": ["companion_persona", "companion_context"], "keywords": ["предпочтен", "стиль", "адаптац", "персонал", "пользователь"]},
    {"id": 17, "key": "safety", "name": "Безопасность", "status": "integrated", "modules": ["security", "companion_self_audit"], "keywords": ["безопас", "риск", "угроз", "секрет", "разрешен"]},
    {"id": 18, "key": "governance", "name": "Управление и контроль", "status": "integrated", "modules": ["meta_architecture", "approval_gates"], "keywords": ["контрол", "подтвержден", "политик", "аудит", "правил"]},
    {"id": 19, "key": "mathematics", "name": "Математический интеллект", "status": "planned", "modules": [], "keywords": ["математ", "формул", "уравнен", "вычисл", "статистик"]},
    {"id": 20, "key": "creativity", "name": "Творческий интеллект", "status": "planned", "modules": [], "keywords": ["творч", "иде", "дизайн", "сценар", "придум"]},
    {"id": 21, "key": "science_engineering", "name": "Наука и инженерия", "status": "partial", "modules": ["scientific_lab", "reasoning_lab"], "keywords": ["наук", "эксперимент", "инженер", "гипотез", "лаборатор"]},
    {"id": 22, "key": "strategy", "name": "Экономический и стратегический анализ", "status": "planned", "modules": [], "keywords": ["стратег", "эконом", "бюджет", "рынок", "прогноз"]},
    {"id": 23, "key": "multi_agent", "name": "Многоагентная архитектура", "status": "partial", "modules": ["cognitive_council"], "keywords": ["агент", "команд", "совет", "роли", "многоагент"]},
    {"id": 24, "key": "reliable_autonomy", "name": "Надёжная автономность", "status": "partial", "modules": ["agent_execution", "isolated_candidate_lab"], "keywords": ["надёж", "повтор", "восстанов", "отказ", "идемпотент"]},
    {"id": 25, "key": "frontier_architecture", "name": "Предельная архитектура", "status": "planned", "modules": [], "keywords": ["предель", "архитектур", "синтез", "единое ядро", "сверх"]},
]

def architecture_status() -> dict:
    """Return bounded inventory; status is implementation maturity, not intelligence."""
    counts = {key: sum(1 for core in CORES if core["status"] == key)
              for key in ("integrated", "partial", "planned")}
    return {
        "engine": "VERSAL 25-DOMAIN COGNITIVE ARCHITECTURE",
        "version": "1.0.0",
        "domain_count": len(CORES),
        "status_counts": counts,
        "cores": [
            {"id": core["id"], "key": core["key"], "name": core["name"],
             "status": core["status"], "known_modules": list(core["modules"]),
             "independent_model": False}
            for core in CORES
        ],
        "coordination": {
            "mode": "bounded_deterministic_routing",
            "shared_context": "provided_task_only",
            "provider_calls": 0,
            "tool_execution": False,
            "memory_mutation": False,
            "production_mutation": False,
        },
        "limitations": [
            "25 доменов зарегистрированы как архитектурные направления, а не как 25 независимых обученных моделей.",
            "Статус integrated означает наличие связанного программного модуля, а не полную реализацию всех функций направления.",
            "Маршрутизация является ограниченной эвристикой по ключевым словам, а не полноценным семантическим пониманием.",
            "Наличие ядра не доказывает сознание, человеческий уровень интеллекта или истинность выводов.",
        ],
    }

def coordinate_task(task: str) -> dict:
    """Select a small set of relevant domains without calling providers or executing tools."""
    if not isinstance(task, str) or not task.strip() or len(task) > MAX_TASK_CHARS:
        raise ValueError("task_must_be_nonempty_string_within_limit")
    # Normalize common Russian orthographic variants and whitespace before
    # matching. Keep substring stems because the registry intentionally stores
    # Russian word stems (e.g. "разработ", "провер").
    normalized = " ".join(task.casefold().replace("ё", "е").split())
    ranked = []
    for core in CORES:
        english_terms = ENGLISH_ROUTING_KEYWORDS.get(core["key"], [])
        candidate_terms = [*core["keywords"], *english_terms]
        hits = sorted({term for term in candidate_terms
                       if term.casefold().replace("ё", "е") in normalized})
        if hits:
            # Longer phrases carry more information than short generic stems.
            # The score is a routing heuristic, never a confidence probability.
            score = sum(1 + min(len(term), 20) / 20 for term in hits)
            ranked.append((score, core["id"], core, hits))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    # Reserve two slots for mandatory safety and governance review lenses.
    # This guarantees both are present even when a task matches many domains.
    selected = ranked[:MAX_SELECTED_CORES - 2]
    if not selected:
        selected = [(0, 1, CORES[0], [])]
    selected_ids = {item[2]["id"] for item in selected}
    for required_id in (17, 18):
        if required_id not in selected_ids:
            core = CORES[required_id - 1]
            selected.append((0, core["id"], core, []))
    return {
        "engine": "VERSAL 25-DOMAIN COORDINATOR",
        "mode": "weighted_deterministic_keyword_routing",
        "task_length": len(task),
        "routing_diagnostics": {
            "candidate_core_count": len(ranked),
            "selected_core_count": len(selected),
            "unmatched_task": not bool(ranked),
            "ranking_rule": "distinct keyword hits with a small specificity weight; ties use stable core ID",
            "score_is_probability": False,
        },
        "selected_cores": [
            {"id": core["id"], "key": core["key"], "name": core["name"],
             "status": core["status"], "matched_terms": hits}
            for _, _, core, hits in selected
        ],
        "routing_limit": MAX_SELECTED_CORES,
        "safety_review_always_included": True,
        "execution_performed": False,
        "provider_calls": 0,
        "memory_written": False,
        "next_stage": "Connect selected domains to typed interfaces and independently verified outputs.",
        "routing_is_execution": False,
        "limitations": [
            "Маршрут указывает рекомендуемые направления анализа, но не запускает их модули.",
            "Совпадение ключевых слов не гарантирует, что выбраны все релевантные направления.",
            "Статусы модулей не означают независимость моделей или проверенную точность.",
        ],
    }
