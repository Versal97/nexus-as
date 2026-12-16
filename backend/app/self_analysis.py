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


def build_recursive_evolution_report(
    registry: dict,
    inventory: dict,
    experiment_rows: list[dict],
    benchmark_rows: list[dict],
) -> dict:
    """Build a budget-free, evidence-only recursive evolution scorecard.

    It ranks the next improvement from measured system state and recorded
    experiment outcomes. It does not call a model or execute any proposed work.
    """
    items = registry.get("items") or []
    counts = registry.get("counts") or {}
    ci = registry.get("ci") or {"state": "unavailable"}
    experiments = [row for row in experiment_rows if isinstance(row, dict)]
    benchmarks = [row for row in benchmark_rows if isinstance(row, dict)]

    statuses = {}
    for row in experiments:
        status = str(row.get("status") or "unknown")
        statuses[status] = statuses.get(status, 0) + 1
    validated = statuses.get("validated", 0)
    rejected = statuses.get("rejected", 0)
    completed = validated + rejected

    latest_benchmark = benchmarks[0] if benchmarks else None
    benchmark_delta = None
    if latest_benchmark is not None:
        try:
            benchmark_delta = round(
                float(latest_benchmark["candidate_score"]) -
                float(latest_benchmark["baseline_score"]), 3
            )
        except (KeyError, TypeError, ValueError):
            benchmark_delta = None

    available = int(counts.get("available", 0) or 0)
    partial = int(counts.get("partial", 0) or 0)
    planned = int(counts.get("planned", 0) or 0)
    total = int(counts.get("total", len(items)) or len(items))
    findings = []

    latest_ci = ci.get("latest_run") or {}
    if ci.get("state") != "available":
        findings.append({
            "id": "ci_evidence",
            "priority": 100,
            "state": "unknown",
            "evidence": "GitHub Actions evidence is unavailable.",
            "action": "Restore CI evidence before drawing conclusions about release quality.",
            "provider_calls": 0,
        })
    elif latest_ci.get("status") != "completed" or latest_ci.get("conclusion") != "success":
        findings.append({
            "id": "ci_evidence",
            "priority": 100,
            "state": "attention",
            "evidence": "The latest main-branch CI run is not confirmed successful.",
            "action": "Inspect and repair the latest CI run before adding more capabilities.",
            "provider_calls": 0,
        })

    if not benchmarks:
        findings.append({
            "id": "benchmark_baseline",
            "priority": 90,
            "state": "missing",
            "evidence": "No benchmark run is recorded for this evolution session.",
            "action": "Run and freeze a versioned benchmark baseline before comparing an improvement.",
            "provider_calls": 1,
        })
    elif benchmark_delta is not None and benchmark_delta < 0:
        findings.append({
            "id": "benchmark_regression",
            "priority": 95,
            "state": "regression",
            "evidence": "The latest recorded candidate score is below its baseline by " + str(abs(benchmark_delta)) + ".",
            "action": "Inspect the regressed benchmark cases and reject promotion until the baseline is recovered.",
            "provider_calls": 0,
        })

    if completed == 0:
        findings.append({
            "id": "experiment_feedback",
            "priority": 80,
            "state": "missing",
            "evidence": "No evolution experiment has a measured validated or rejected outcome.",
            "action": "Complete one small proposed experiment and record its metric plus reproducible evidence.",
            "provider_calls": 0,
        })
    elif rejected > validated:
        findings.append({
            "id": "experiment_feedback",
            "priority": 75,
            "state": "negative_signal",
            "evidence": str(rejected) + " rejected versus " + str(validated) + " validated recorded experiments.",
            "action": "Review why recent experiments failed and change the hypothesis before proposing a similar one.",
            "provider_calls": 0,
        })

    if partial or planned:
        findings.append({
            "id": "capability_gaps",
            "priority": 60,
            "state": "partial",
            "evidence": str(partial) + " partial and " + str(planned) + " planning-only capabilities out of " + str(total) + ".",
            "action": "Choose one high-value partial capability and connect its implementation to executable tests.",
            "provider_calls": 0,
        })

    if not findings:
        findings.append({
            "id": "expand_heldout_evaluation",
            "priority": 50,
            "state": "ready",
            "evidence": "CI, benchmark, and experiment outcome evidence are present with no higher-priority blocker detected.",
            "action": "Expand the held-out benchmark with new adversarial and real-world task classes, then compare against the frozen baseline.",
            "provider_calls": 0,
        })

    findings.sort(key=lambda item: (-item["priority"], item["id"]))
    next_action = findings[0]
    if latest_ci.get("status") == "completed" and latest_ci.get("conclusion") == "success":
        ci_state = "passed"
    elif ci.get("state") != "available":
        ci_state = "unknown"
    else:
        ci_state = "attention"

    if ci_state != "passed":
        stage = "stabilize"
    elif not benchmarks:
        stage = "instrument"
    elif completed == 0:
        stage = "experiment"
    elif validated > 0 and (benchmark_delta is None or benchmark_delta >= 0):
        stage = "measured_improvement"
    else:
        stage = "learn_from_results"

    return {
        "engine": "VERSAL RECURSIVE EVOLUTION",
        "version": "5.0.0",
        "mode": "deterministic_evidence_driven",
        "stage": stage,
        "scorecard": {
            "ci": ci_state,
            "capabilities": {
                "total": total,
                "available": available,
                "partial": partial,
                "planned": planned,
            },
            "benchmark": {
                "runs": len(benchmarks),
                "suite_version": latest_benchmark.get("suite_version") if latest_benchmark else None,
                "baseline_score": latest_benchmark.get("baseline_score") if latest_benchmark else None,
                "candidate_score": latest_benchmark.get("candidate_score") if latest_benchmark else None,
                "delta": benchmark_delta,
            },
            "experiments": {
                "total": len(experiments),
                "by_status": statuses,
                "measured_outcomes": completed,
                "validated": validated,
                "rejected": rejected,
            },
            "runtime_inventory": {
                key: inventory.get(key)
                for key in ("chat_messages", "memories", "tasks", "learning_proposals_pending", "benchmark_runs")
            },
        },
        "learning_signal": (
            "positive" if validated > rejected
            else "negative" if rejected > validated
            else "insufficient_evidence"
        ),
        "next_best_action": next_action,
        "ranked_findings": findings[:5],
        "evolution_loop": [
            "observe real system evidence",
            "rank one measurable weakness",
            "define a bounded experiment against a frozen baseline",
            "record the measured outcome and evidence",
            "change future priorities using previous outcomes",
        ],
        "limitations": [
            "This controller ranks evidence and priorities; it does not change model weights.",
            "A benchmark score is only meaningful for its named suite version and rubric.",
            "Provider configuration does not prove available quota or successful inference.",
            "The report uses aggregate metadata and experiment metrics, not private chat or memory content.",
        ],
        "execution_policy": {
            "provider_calls": 0,
            "private_conversation_data_read": False,
            "memory_content_read": False,
            "code_executed": False,
            "production_changed": False,
            "automatic_merge_or_deploy": False,
            "human_approval_required": True,
        },
    }
