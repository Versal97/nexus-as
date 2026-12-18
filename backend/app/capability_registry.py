"""Evidence-backed capability registry for VERSAL.

The registry reports what the running API actually registers. It never treats a
planned capability as executable and never claims a CI pass that the runtime
cannot independently verify.
"""
from datetime import datetime, timezone


CAPABILITY_DEFINITIONS = [
    {
        "id": "conversation",
        "name": "Диалог и объяснения",
        "status": "available",
        "source": "backend/app/main.py",
        "endpoints": ["/v1/chat"],
        "tests": [],
        "execution": "Облачный диалог; требует настроенную модель.",
        "conditions": ["Наличие OPENAI_API_KEY на сервере."],
    },
    {
        "id": "research",
        "name": "Веб-исследование",
        "status": "partial",
        "source": "backend/app/main.py",
        "endpoints": ["/v1/chat"],
        "tests": ["backend/tests/test_agent_orchestrator.py"],
        "execution": "Поиск доступен как опция web_search в запросе чата.",
        "conditions": ["Веб-поиск должен быть явно включён для запроса."],
    },
    {
        "id": "knowledge_research",
        "name": "Доказательное веб-исследование",
        "requires_provider": True,
        "status": "available",
        "source": "backend/app/research_knowledge.py",
        "endpoints": [
            "/v1/knowledge/research",
            "/v1/knowledge/autonomous-research",
            "/v1/knowledge/items",
            "/v1/knowledge/items/{item_id}/decision",
        ],
        "tests": ["backend/tests/test_research_knowledge.py"],
        "execution": "Планирует 2–4 независимых подисследования, выполняет отдельный веб-поиск по каждому и сохраняет результаты с URL-цитатами при наличии не менее двух доменов-источников.",
        "conditions": ["Требуется настроенный провайдер и доступ к веб-поиску; один запуск ограничен максимум четырьмя поисковыми запросами плюс планированием.",
                       "Каждая запись остаётся pending до отдельного решения человека; автоматического одобрения и записи в память нет."],
    },
    {
        "id": "mind_forge",
        "name": "VERSAL Mind Forge",
        "requires_provider": True,
        "status": "available",
        "source": "backend/app/mind_forge.py",
        "endpoints": [
            "/v1/mind-forge/status",
            "/v1/mind-forge/synthesize",
            "/v1/mind-forge/from-knowledge",
            "/v1/mind-forge/items",
            "/v1/mind-forge/items/{item_id}/critique",
            "/v1/mind-forge/items/{item_id}/decision",
        ],
        "tests": ["backend/tests/test_mind_forge.py"],
        "execution": "Синтезирует гипотезы и методы, сохраняет их как предложения и поддерживает отдельную критику.",
        "conditions": ["Требуется настроенный провайдер.",
                       "Предложения не становятся памятью до явного одобрения; код не исполняется."],
    },
    {
        "id": "research_cycle",
        "name": "Автоматизированный цикл исследования",
        "requires_provider": True,
        "status": "available",
        "source": "backend/app/research_cycle.py",
        "endpoints": ["/v1/mind-forge/research-cycle"],
        "tests": ["backend/tests/test_research_cycle.py"],
        "execution": "Объединяет только одобренные исследования этой же сессии, синтез и критическую проверку.",
        "conditions": ["Требуются одобренные исследовательские записи и настроенный провайдер.",
                       "Результат остаётся pending; одобрение, исполнение кода и production-изменения не выполняются."],
    },
    {
        "id": "mathematical_reasoning",
        "name": "Математическое и количественное рассуждение",
        "status": "available",
        "source": "backend/app/reasoning_lab.py",
        "endpoints": ["/v1/reasoning/status", "/v1/reasoning/calculate"],
        "tests": ["backend/tests/test_reasoning_lab.py"],
        "execution": "Детерминированные ограниченные вычисления, подстановка переменных, математические функции и логические сравнения без вызова AI-провайдера.",
        "conditions": ["Поддерживается ограниченный набор выражений; это не автоматическое доказательство произвольных теорем."],
    },
    {
        "id": "scientific_modeling",
        "name": "Научное моделирование и проверка гипотез",
        "status": "available",
        "source": "backend/app/scientific_lab.py",
        "endpoints": ["/v1/scientific-lab/status", "/v1/scientific-lab/simulate", "/v1/scientific-lab/experiments", "/v1/scientific-lab/experiments/{experiment_id}", "/v1/scientific-lab/experiments/{experiment_id}/review"],
        "tests": ["backend/tests/test_scientific_lab.py"],
        "execution": "Детерминированное моделирование параметров, альтернативных сценариев, однофакторный анализ чувствительности и метрики ошибки по фактическим данным.",
        "conditions": ["Требуется задавать формулы и параметры; выводы зависят от корректности модели.",
                       "Эксперименты сохраняются в рамках сессии; отметка проверки является решением пользователя, а не научным доказательством; произвольный код не исполняется; AI-провайдер не требуется."],
    },
    {
        "id": "coding",
        "name": "Создание кода в проектном workspace",
        "status": "partial",
        "source": "backend/app/agent_orchestrator.py",
        "endpoints": [
            "/v1/agent/plan",
            "/v1/agent/execute-step",
            "/v1/workspaces/status",
            "/v1/workspaces",
            "/v1/workspaces/{project_id}",
        ],
        "tests": ["backend/tests/test_agent_orchestrator.py", "backend/tests/test_project_workspaces.py"],
        "execution": "Создаёт файлы в изолированном workspace текущей сессии и проверяет синтаксис Python; не изменяет исходный репозиторий и не запускает произвольный код.",
        "conditions": [
            "Нужны project_id и относительный file_path; файлы сохраняются только в workspace проекта.",
            "Изменение production-репозитория проходит отдельный workflow с проверкой и pull request; произвольный shell и выполнение кода на API-хосте запрещены.",
        ],
    },
    {
        "id": "code_review",
        "name": "Анализ и улучшение кода",
        "status": "partial",
        "source": "backend/app/code_review_skill.py",
        "endpoints": ["/v1/skills/catalog", "/v1/skills/code-review"],
        "tests": ["backend/tests/test_code_review_skill.py"],
        "execution": "Статический анализ и черновик исправления; исходный код не исполняется и файлы не меняются.",
        "conditions": ["Применение патча требует отдельной проверки и подтверждения человека."],
    },
    {
        "id": "offline_document_extraction",
        "name": "Офлайн-извлечение текста из документов",
        "status": "available",
        "source": "backend/app/file_library.py",
        "endpoints": ["/v1/files", "/v1/files/{file_id}/extract"],
        "tests": ["backend/tests/test_file_library.py", "backend/tests/test_document_extractors.py"],
        "execution": "Извлекает ограниченный текст из TXT, MD, DOCX, CSV, XLSX, PPTX и поддерживаемых файлов ZIP без облачной модели и без исполнения содержимого.",
        "conditions": [
            "Файлы изолированы по владельцу; лимит извлечённого текста — 100 000 символов.",
            "PDF требует отдельного анализатора; PDF внутри ZIP пропускаются с явной отметкой.",
            "Содержимое документа считается недоверенными данными и никогда не запускается как код.",
        ],
    },
    {
        "id": "documents",
        "name": "Анализ документов",
        "status": "available",
        "source": "backend/app/main.py",
        "endpoints": ["/v1/documents/analyze"],
        "tests": [],
        "execution": "Обработка документов через API.",
        "conditions": ["Ограничения размера и поддерживаемых форматов применяются endpoint-ом."],
    },
    {
        "id": "images",
        "name": "Генерация и редактирование изображений",
        "status": "available",
        "source": "backend/app/main.py",
        "endpoints": ["/v1/images", "/v1/images/edit"],
        "tests": [],
        "execution": "Изображения через облачный API.",
        "conditions": ["Требуется настроенная облачная модель."],
    },
    {
        "id": "speech",
        "name": "Распознавание и озвучивание речи",
        "status": "partial",
        "source": "backend/app/cognitive_core.py",
        "endpoints": [
            "/v1/audio/transcribe", "/v1/audio/speech/control",
            "/v1/cognition/speech/settings", "/v1/cognition/speech/plan"
        ],
        "tests": ["backend/tests/test_cognitive_core.py"],
        "execution": "Озвучивание управляется когнитивным ядром и выполняется локальным синтезатором iPhone/Safari без платного TTS API; настройки профиля доступны владельцу через защищённый API, а план речи строится по сохранённому профилю.",
        "conditions": [
            "Системные голоса, произношение и качество локального синтеза зависят от iOS/Safari.",
            "Распознавание речи использует текущую серверную конфигурацию и может требовать внешнюю квоту.",
            "Тембр и создание уникального голоса локальным синтезатором не поддерживаются.",
        ],
    },
    {
        "id": "memory",
        "name": "Память и история диалогов",
        "status": "available",
        "source": "backend/app/main.py",
        "endpoints": ["/v1/memory", "/v1/history"],
        "tests": [],
        "execution": "Сохранение, чтение и удаление памяти через API.",
        "conditions": ["Данные ограничены session_id и настройкой хранилища."],
    },
    {
        "id": "living_brain",
        "name": "Living Brain и журнал задач",
        "status": "available",
        "source": "backend/app/living_brain.py",
        "endpoints": ["/v1/brain/status", "/v1/brain/tasks"],
        "tests": ["backend/tests/test_living_brain.py"],
        "execution": "Статус и учёт задач; сам по себе не запускает внешние действия.",
        "conditions": ["Внешнее исполнение действий отключено."],
    },
    {
        "id": "learning",
        "name": "Контролируемое самообучение",
        "status": "partial",
        "source": "backend/app/self_learning.py",
        "endpoints": ["/v1/learning/reflect"],
        "tests": ["backend/tests/test_self_learning.py"],
        "execution": "Предложения и проверка поведения с ручным подтверждением.",
        "conditions": ["Одобрение человека обязательно; веса модели автоматически не меняются."],
    },
    {
        "id": "self_improvement",
        "name": "Управляемое самосовершенствование VERSAL",
        "status": "available",
        "source": "backend/app/learning_evaluation.py",
        "endpoints": ["/v1/learning/improvement/status", "/v1/learning/improvement/cycle", "/v1/learning/improvement/history"],
        "tests": ["backend/tests/test_learning_governor.py"],
        "execution": "Запускает бесплатные детерминированные регрессионные проверки; при полном успехе выявляет слабые места по агрегированным оценкам и создаёт предложения для изолированной проверки.",
        "conditions": [
            "Цикл не вызывает AI-провайдеров и не подключает платные сервисы.",
            "Автоматическое изменение исходников, обучение весов и продвижение в production отключены; изменения поведения требуют проверки и отдельного одобрения."
        ],
    },
    {
        "id": "dialogue_quality_audit",
        "name": "Оценка качества мышления и общения",
        "requires_provider": True,
        "status": "available",
        "source": "backend/app/learning_evaluation.py",
        "endpoints": ["/v1/learning/evaluate", "/v1/learning/evaluations"],
        "tests": ["backend/tests/test_learning_evaluation.py"],
        "execution": "Оценивает недавний диалог по ясности, релевантности, структуре рассуждения, калибровке неопределённости и полезности; сохраняет только ограниченный отчёт.",
        "conditions": [
            "Пользователь запускает оценку явно; перед отправкой провайдеру маскируются распространённые секреты и контактные данные.",
            "Оценка является диагностикой той же модели, а не независимой проверкой фактов; она не меняет память или веса модели.",
        ],
    },
    {
        "id": "evolution",
        "name": "Эволюция и предложения улучшений",
        "status": "available",
        "source": "backend/app/evolution_lab.py",
        "endpoints": [
            "/v1/evolution/engine/status",
            "/v1/evolution/engine/cycles",
            "/v1/evolution/engine/proposals",
            "/v1/evolution/engine/audit",
        ],
        "tests": ["backend/tests/test_autonomous_evolution.py"],
        "execution": "Анализ и регистрация предложений; одобрение не выполняет код.",
        "conditions": ["Изменения кода и деплой требуют отдельного процесса и разрешения."],
    },
    {
        "id": "video",
        "name": "Генерация видео",
        "status": "partial",
        "source": "backend/app/main.py",
        "endpoints": ["/v1/music-video/generate", "/v1/media/tasks/{task_id}"],
        "tests": [],
        "execution": "Вызов внешнего провайдера и получение статуса задачи.",
        "conditions": ["Требуется ключ внешнего провайдера; доступность и тариф провайдера могут меняться."],
    },
    {
        "id": "cognitive_council",
        "name": "Мультипроходный когнитивный анализ",
        "status": "partial",
        "requires_provider": True,
        "source": "backend/app/cognitive_council.py",
        "endpoints": ["/v1/cognitive/council/status", "/v1/cognitive/council"],
        "tests": ["backend/tests/test_cognitive_council.py"],
        "execution": "Четыре аналитических прохода с синтезом на одной настроенной модели.",
        "conditions": ["Это не независимые модели; совпадение ролей не доказывает истинность.", "Требуется настроенный провайдер; внешний поиск и запись в память не выполняются."],
    },
    {
        "id": "answer_verification",
        "name": "Вторая проверка ответа",
        "status": "partial",
        "requires_provider": True,
        "source": "backend/app/answer_verification.py",
        "endpoints": ["/v1/chat"],
        "tests": ["backend/tests/test_answer_verification.py"],
        "execution": "Отдельный ограниченный проверочный проход включается флагом verify_answer в запросе чата.",
        "conditions": ["Используется та же модель и провайдер; это не независимая проверка внешних фактов.", "Дополнительный проход требует отдельного запроса к провайдеру."],
    },
    {
        "id": "knowledge_auditor",
        "name": "Аудит знаний по свежим источникам",
        "status": "partial",
        "requires_provider": True,
        "source": "backend/app/knowledge_auditor.py",
        "endpoints": ["/v1/knowledge/items/{item_id}/audit", "/v1/knowledge/audits"],
        "tests": ["backend/tests/test_knowledge_auditor.py"],
        "execution": "Повторно сверяет сохранённое исследование с новым веб-поиском и сохраняет отдельный отчёт.",
        "conditions": ["Требуется доступный провайдер с веб-поиском.", "Исходное знание не меняется; отчёт требует решения человека и не гарантирует истинность."],
    },
    {
        "id": "browser_automation",
        "name": "Управление браузером",
        "status": "planned",
        "source": "external_isolated_browser_worker_not_configured",
        "endpoints": [],
        "tests": ["backend/tests/test_capability_registry.py"],
        "execution": "Не подключено: API не управляет браузером и не выполняет действия на сторонних сайтах.",
        "conditions": [
            "Для реализации нужен отдельный изолированный browser-worker с Playwright, очередью задач и аутентификацией между сервисами.",
            "Нужны allowlist доменов, лимиты времени и действий, запрет доступа к localhost и cloud metadata, журнал действий и подтверждение пользователя для отправки форм, покупок и других внешних изменений.",
            "Worker и его секреты должны быть развёрнуты отдельно; наличие API или GitHub доступа не означает, что браузер подключён.",
        ],
    },
    {
        "id": "open_ended_intelligence",
        "name": "Открытый цикл развития способностей",
        "status": "available",
        "source": "backend/app/open_ended_intelligence.py",
        "endpoints": [
            "/v1/intelligence/open-ended/status",
            "/v1/intelligence/open-ended/cycle",
            "/v1/intelligence/open-ended/cycle/{cycle_id}/results",
            "/v1/intelligence/open-ended/history",
        ],
        "optional_endpoints": [
            "/v1/intelligence/open-ended/progress",
            "/v1/intelligence/open-ended/improvement-plan",
            "/v1/intelligence/open-ended/evaluate-candidate",
            "/v1/intelligence/open-ended/candidate-evaluations",
            "/v1/intelligence/open-ended/next-experiment",
            "/v1/intelligence/open-ended/schedule-next-cycle",
            "/v1/intelligence/open-ended/diagnostics",
            "/v1/intelligence/open-ended/next-hypothesis",
        ],
        "tests": ["backend/tests/test_open_ended_intelligence.py"],
        "execution": "Повторяемые сессионные циклы создают новые пакеты проверок семи измерений способностей и сохраняют фактические результаты; общего лимита циклов нет.",
        "conditions": [
            "Планирование тестов не доказывает общий или неограниченный интеллект; рост подтверждается только воспроизводимыми результатами.",
            "Каждый цикл ограничен восемью заданиями; тесты и результаты должны быть выполнены и представлены отдельно.",
            "Нет автоматического исполнения кода, изменения весов, разблокировки навыков или продвижения в production.",
        ],
    },
    {
        "id": "project_workspaces",
        "name": "Проектные рабочие пространства",
        "status": "available",
        "source": "backend/app/project_workspaces.py",
        "endpoints": ["/v1/workspaces/status", "/v1/workspaces", "/v1/workspaces/{project_id}"],
        "tests": ["backend/tests/test_project_workspaces.py"],
        "execution": "Сессиям доступны отдельные проекты, цели, задачи, решения и заметки.",
        "conditions": ["Изоляция действует по session_id; это не полноценная система пользовательских аккаунтов."],
    },
]

STATUS_LABELS = {
    "available": "Доступно по API",
    "partial": "Частично доступно",
    "planned": "Только планирование",
}


def build_capability_registry(routes, checked_at=None, ci_status=None, provider_configured=None):
    """Build a truthful snapshot from registered API paths and static test evidence."""
    # Accept both FastAPI route objects and canonical OpenAPI path strings.
    # The registry endpoint passes app.openapi()["paths"].keys(), ensuring the
    # diagnostic uses the same path table that clients see in /openapi.json.
    registered = set()
    for route in routes:
        path = route if isinstance(route, str) else getattr(route, "path", None)
        if path:
            registered.add(path)
    timestamp = checked_at or datetime.now(timezone.utc).isoformat()
    items = []
    for definition in CAPABILITY_DEFINITIONS:
        required_endpoints = list(definition["endpoints"])
        optional_endpoints = list(definition.get("optional_endpoints", []))
        endpoints = required_endpoints + optional_endpoints
        present = [path for path in endpoints if path in registered]
        missing = [path for path in required_endpoints if path not in registered]
        planned = definition["status"] == "planned"
        if planned:
            status = "planned"
        elif not present:
            status = "planned"
        elif missing or definition["status"] == "partial":
            status = "partial"
        else:
            status = "available"
        requires_provider = bool(definition.get("requires_provider"))
        provider_state = (
            "not_required" if not requires_provider else
            "not_checked" if provider_configured is None else
            "configured_not_connectivity_tested" if provider_configured else
            "missing"
        )
        if requires_provider and provider_configured is False and status == "available":
            status = "partial"
        ci_status = ci_status or {"state": "unavailable", "latest_run": None, "last_successful_run": None}
        latest_run = ci_status.get("latest_run") or {}
        latest_result = (
            latest_run.get("conclusion") or latest_run.get("status") or "not_reported"
            if ci_status.get("state") == "available" else "not_reported"
        )
        tests = [
            {"path": path, "evidence": "github_actions", "latest_result": latest_result,
             "run_url": latest_run.get("html_url")}
            for path in definition["tests"]
        ]
        last_success = ci_status.get("last_successful_run") or {}
        items.append({
            "id": definition["id"],
            "name": definition["name"],
            "status": status,
            "status_label": STATUS_LABELS[status],
            "execution": definition["execution"],
            "provider_state": provider_state,
            "source": definition["source"],
            "endpoints": endpoints,
            "registered_endpoints": present,
            "missing_endpoints": missing,
            "test_evidence": tests,
            "last_checked_at": timestamp,
            "last_successful_test_at": last_success.get("updated_at"),
            "verification": {
                "route_registration": "passed" if required_endpoints and not missing else ("partial" if present else "not_registered"),
                "automated_test_result": latest_result if ci_status.get("state") == "available" else "not_reported_by_runtime",
            },
            "conditions": list(definition["conditions"]),
        })
    counts = {status: sum(1 for item in items if item["status"] == status)
              for status in ("available", "partial", "planned")}
    return {
        "registry_version": "1.0.0",
        "checked_at": timestamp,
        "source": "live_openapi_path_table_and_github_actions",
        "ci": ci_status,
        "counts": counts,
        "items": items,
        "note": (
            "Проверка подтверждает регистрацию маршрутов API и отдельно показывает "
            "последний результат GitHub Actions. Успешный CI не гарантирует доступность "
            "внешних провайдеров в production. Наличие ключа провайдера не подтверждает баланс, квоты или успешность реального запроса."
        ),
    }
