"""Evidence-backed, read-only self-analysis for VERSAL AI.

This module summarizes verified runtime inventory and capability evidence.
It does not inspect private message content, call a model, execute code, or
perform production changes.
"""
from datetime import datetime, timezone


def build_self_analysis_report(registry: dict, inventory: dict) -> dict:
    """Turn capability/CI/inventory evidence into bounded, explainable findings."""
    items = registry.get("items") or []
    counts = registry.get("counts") or {}
    ci = registry.get("ci") or {"state": "unavailable"}
    findings = []

    if ci.get("state") != "available":
        findings.append({
            "id": "ci_evidence_unavailable",
            "severity": "unknown",
            "title": "Нет подтверждённых данных CI",
            "detail": "GitHub Actions не вернул данные; состояние тестов нельзя считать успешным или неуспешным.",
            "recommended_action": "Повторить проверку CI и не делать вывод о качестве релиза без результата.",
        })
    else:
        latest = ci.get("latest_run") or {}
        conclusion = latest.get("conclusion")
        status = latest.get("status")
        if status != "completed" or conclusion != "success":
            findings.append({
                "id": "ci_latest_run_not_successful",
                "severity": "warning",
                "title": "Последний запуск CI не подтверждён как успешный",
                "detail": "Последний запуск workflow: " + str(status or "неизвестно") +
                          "; итог: " + str(conclusion or "ещё не опубликован") + ".",
                "recommended_action": "Проверить журнал GitHub Actions и исправить ошибки до выпуска.",
            })

    for item in items:
        if item.get("status") in {"partial", "planned"}:
            findings.append({
                "id": "capability_" + str(item.get("id", "unknown")),
                "severity": "warning" if item.get("status") == "planned" else "info",
                "title": "Возможность требует доработки: " + str(item.get("name", item.get("id", "неизвестно"))),
                "detail": "Текущий статус: " + str(item.get("status_label", item.get("status"))),
                "recommended_action": "Добавить исполняемую реализацию и проверяемые тесты; не показывать планирование как готовое действие.",
            })

    pending = inventory.get("learning_proposals_pending")
    if isinstance(pending, int) and pending > 0:
        findings.append({
            "id": "learning_proposals_pending",
            "severity": "info",
            "title": "Есть предложения самообучения на проверке",
            "detail": "Ожидают решения человека: " + str(pending) + ".",
            "recommended_action": "Рассмотреть предложения; не применять их автоматически.",
        })

    benchmark_runs = inventory.get("benchmark_runs")
    if benchmark_runs == 0:
        findings.append({
            "id": "benchmark_baseline_missing",
            "severity": "info",
            "title": "Нет сохранённых сравнительных тестов моделей",
            "detail": "В журнале этой сессии пока нет запусков benchmark.",
            "recommended_action": "Сформировать и зафиксировать базовую серию тестов до сравнения улучшений.",
        })
    elif benchmark_runs is None:
        findings.append({
            "id": "benchmark_inventory_unavailable",
            "severity": "unknown",
            "title": "История benchmark не проверена",
            "detail": "Таблица тестов не обнаружена в доступном runtime-инвентаре.",
            "recommended_action": "Проверить инициализацию Evolution Lab.",
        })

    unknown_metrics = [
        key for key in ("chat_messages", "memories", "tasks", "learning_proposals_pending", "benchmark_runs")
        if inventory.get(key) is None
    ]
    if unknown_metrics:
        findings.append({
            "id": "runtime_inventory_incomplete",
            "severity": "unknown",
            "title": "Часть runtime-метрик недоступна",
            "detail": "Не удалось получить поля: " + ", ".join(unknown_metrics) + ".",
            "recommended_action": "Проверить миграции и инициализацию соответствующих таблиц.",
        })

    severity_order = {"warning": 0, "unknown": 1, "info": 2}
    findings.sort(key=lambda item: (severity_order.get(item["severity"], 3), item["id"]))
    warnings = sum(item["severity"] == "warning" for item in findings)
    unknown = sum(item["severity"] == "unknown" for item in findings)
    return {
        "engine": "VERSAL EVIDENCE-BACKED SELF-ANALYSIS",
        "version": "1.0.0",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "state": "attention_required" if warnings or unknown else "reviewed",
        "summary": {
            "capabilities_total": len(items),
            "capabilities_available": counts.get("available", 0),
            "capabilities_partial": counts.get("partial", 0),
            "capabilities_planned": counts.get("planned", 0),
            "findings_total": len(findings),
            "warnings": warnings,
            "unknowns": unknown,
        },
        "ci": ci,
        "runtime_inventory": inventory,
        "findings": findings,
        "privacy": {
            "private_message_content_read": False,
            "memory_content_read": False,
            "secrets_read": False,
        },
        "execution_policy": {
            "provider_calls": 0,
            "code_executed": False,
            "external_actions": False,
            "production_changed": False,
            "automatic_merge_or_deploy": False,
            "human_approval_required_for_changes": True,
        },
        "limitations": [
            "Отчёт анализирует доступные метаданные и статусы; он не доказывает правильность ответов модели.",
            "CI-статус не гарантирует доступность внешних провайдеров в production.",
            "Пользовательские сообщения и содержимое памяти не читаются.",
        ],
    }
