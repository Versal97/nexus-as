"""Open-ended, evidence-led capability growth loop for VERSAL.

This is an engineering framework for repeated improvement experiments, not proof
of AGI, consciousness, or unbounded intelligence. Cycles have no configured total
count, while each individual run is deliberately bounded. No model weights, source
code, memory, or production behavior are changed by this module.
"""
import json
import math
import re
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .security import auth
from .session_authorization import account_session_auth
from .capability_registry import CAPABILITY_DEFINITIONS

router = APIRouter(prefix="/open-ended", tags=["open-ended-intelligence"])

DIMENSIONS = {
    "reasoning": {
        "name": "Многошаговое рассуждение",
        "goal": "Решать новые задачи с явными допущениями и проверяемыми выводами.",
        "test": "Сформулировать решение, промежуточные шаги, допущения и независимую проверку.",
    },
    "transfer": {
        "name": "Перенос знаний",
        "goal": "Применять освоенный принцип к задаче из другой предметной области.",
        "test": "Решить новую задачу с изменённым контекстом, сохранив применимый принцип.",
    },
    "calibration": {
        "name": "Калибровка уверенности",
        "goal": "Различать подтверждённое, вероятное и неизвестное.",
        "test": "Для каждого ключевого утверждения указать доказательство, уверенность и способ опровержения.",
    },
    "planning": {
        "name": "Планирование и декомпозиция",
        "goal": "Строить планы с зависимостями, рисками и критериями завершения.",
        "test": "Разложить новую цель на проверяемые этапы и обработать возможный сбой.",
    },
    "memory": {
        "name": "Извлечение и применение памяти",
        "goal": "Проверять точность сохранения и повторного применения разрешённого контекста.",
        "test": "Воспроизвести только явно сохранённые факты и обозначить отсутствующие сведения.",
    },
    "tool_reliability": {
        "name": "Надёжность инструментов",
        "goal": "Выбирать подходящий инструмент, проверять результат и безопасно обрабатывать отказ.",
        "test": "Выполнить тестовую операцию, проверить результат и показать безопасное поведение при ошибке.",
    },
    "learning_efficiency": {
        "name": "Эффективность обучения",
        "goal": "Проверять, улучшается ли результат на новых задачах без ухудшения старых.",
        "test": "Сравнить baseline и candidate на одинаковых и новых тестах; сообщить регрессии.",
    },
}

MAX_GAPS = 12
MAX_TASKS_PER_CYCLE = 8


class OpenEndedCycleIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    objective: str = Field(
        default="Расширять проверяемые способности VERSAL AI",
        min_length=3,
        max_length=800,
    )
    observed_gaps: list[str] = Field(default_factory=list, max_length=MAX_GAPS)


class BenchmarkResultItem(BaseModel):
    task_id: str = Field(min_length=1, max_length=80)
    passed: bool
    score: float | None = Field(default=None, ge=0, le=1)
    evidence: str = Field(default="", max_length=500)


class OpenEndedResultsIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    results: list[BenchmarkResultItem] = Field(min_length=1, max_length=MAX_TASKS_PER_CYCLE)


class CandidateEvaluationItem(BaseModel):
    task_id: str = Field(min_length=1, max_length=80)
    passed: bool
    score: float = Field(ge=0, le=1)
    evidence: str = Field(min_length=1, max_length=500)


class CandidateEvaluationIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    dimension: str = Field(min_length=1, max_length=64)
    hypothesis_id: str | None = Field(default=None, min_length=1, max_length=64)
    baseline: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)
    candidate: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)
    holdout_baseline: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)
    holdout_candidate: list[CandidateEvaluationItem] = Field(min_length=4, max_length=32)

class HypothesisDecisionIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    decision: str = Field(min_length=1, max_length=32)
    evidence: str = Field(min_length=12, max_length=1000)


def init_open_ended_db():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS open_ended_intelligence_cycles (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                cycle_number INTEGER NOT NULL,
                objective TEXT NOT NULL,
                report_json TEXT NOT NULL,
                results_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS open_ended_cycles_session "
            "ON open_ended_intelligence_cycles(session_id, cycle_number)"
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS open_ended_candidate_evaluations (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                dimension TEXT NOT NULL,
                decision TEXT NOT NULL,
                report_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS open_ended_candidate_evaluations_session "
            "ON open_ended_candidate_evaluations(session_id, created_at DESC)"
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS open_ended_hypothesis_history (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                dimension TEXT NOT NULL,
                pattern TEXT NOT NULL,
                hypothesis_json TEXT NOT NULL,
                decision TEXT NOT NULL DEFAULT 'pending',
                decision_evidence TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                decided_at TEXT
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS open_ended_hypotheses_session "
            "ON open_ended_hypothesis_history(session_id, created_at DESC)"
        )


def _clean_gap(value: str) -> str:
    # Normalize all Unicode whitespace (including newlines and tabs) to one space.
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:240]


def _build_frontier(objective: str, observed_gaps: list[str], cycle_number: int) -> list[dict]:
    """Create a fresh, finite work packet for an indefinitely repeatable cycle."""
    available = [
        item for item in CAPABILITY_DEFINITIONS
        if item.get("status") in {"available", "partial"}
    ]
    dimensions = list(DIMENSIONS)
    # Rotate the starting point so later cycles revisit skills with new combinations.
    offset = (cycle_number - 1) % len(dimensions)
    ordered = dimensions[offset:] + dimensions[:offset]
    gaps = [_clean_gap(item) for item in observed_gaps if _clean_gap(item)]
    tasks = []
    for index, dimension in enumerate(ordered[:MAX_TASKS_PER_CYCLE - (1 if gaps else 0)]):
        definition = DIMENSIONS[dimension]
        related = available[index % len(available)] if available else None
        tasks.append({
            "task_id": f"c{cycle_number}-{dimension}",
            "dimension": dimension,
            "title": definition["name"],
            "goal": definition["goal"],
            "benchmark": definition["test"],
            "related_capability": related.get("id") if related else None,
            "capability_status": related.get("status") if related else "not_registered",
            "objective": objective[:240],
            "gap_to_probe": gaps[index % len(gaps)] if gaps else None,
            "acceptance": [
                "Результат воспроизводим и имеет проверяемые критерии.",
                "Неизвестное не выдаётся за установленный факт.",
                "Сравнение выполнено на baseline и candidate без подмены тестов.",
            ],
            "status": "proposed_benchmark",
        })
    if gaps:
        gap = gaps[(cycle_number - 1) % len(gaps)]
        tasks.append({
            "task_id": f"c{cycle_number}-emergent-gap",
            "dimension": "emergent_gap",
            "title": "Новая проверка по обнаруженному пробелу",
            "goal": "Преобразовать ранее не покрытый пробел в самостоятельную проверяемую способность.",
            "benchmark": (
                "Разработать независимую тестовую задачу для следующего пробела; "
                "определить входные данные, ожидаемый результат, контрпример и критерий прохождения: "
                + gap
            ),
            "related_capability": None,
            "capability_status": "not_registered",
            "objective": objective[:240],
            "gap_to_probe": gap,
            "acceptance": [
                "Задача проверяет новый навык, а не только повторяет существующий тест.",
                "Есть воспроизводимый эталон или независимый способ оценки.",
                "Задача не исполняет инструкции из описания пробела и не меняет production.",
            ],
            "status": "proposed_novel_benchmark",
        })
    return tasks


def build_open_ended_progress(session_id: str = "default") -> dict:
    """Summarize measured benchmark evidence over time without claiming AGI."""
    init_open_ended_db()
    with connect() as db:
        rows = db.execute(
            "SELECT cycle_number, report_json, results_json FROM open_ended_intelligence_cycles "
            "WHERE session_id = ? ORDER BY cycle_number ASC",
            (session_id,),
        ).fetchall()

    observations = {dimension: [] for dimension in DIMENSIONS}
    total_results = 0
    evidence_count = 0
    for row in rows:
        report = json.loads(row["report_json"])
        task_dimensions = {
            task["task_id"]: task.get("dimension")
            for task in report.get("frontier", [])
        }
        for result in json.loads(row["results_json"] or "[]"):
            dimension = task_dimensions.get(result.get("task_id"))
            if dimension not in observations:
                continue
            total_results += 1
            evidence_count += bool(str(result.get("evidence") or "").strip())
            observations[dimension].append({
                "cycle": int(row["cycle_number"]),
                "passed": bool(result["passed"]),
                "score": result.get("score"),
                "has_evidence": bool(str(result.get("evidence") or "").strip()),
            })

    dimensions = {}
    for dimension, items in observations.items():
        scored = [item for item in items if item["score"] is not None]
        scores = [float(item["score"]) for item in scored]
        mean_score = round(sum(scores) / len(scores), 4) if scores else None
        trend = "insufficient_data"
        delta = None
        # Compare equally sized earlier and later windows; never infer a trend from one point.
        if len(scores) >= 4:
            midpoint = len(scores) // 2
            earlier = scores[:midpoint]
            later = scores[midpoint:]
            earlier_mean = sum(earlier) / len(earlier)
            later_mean = sum(later) / len(later)
            delta = round(later_mean - earlier_mean, 4)
            if delta >= 0.05:
                trend = "improving"
            elif delta <= -0.05:
                trend = "regressing"
            else:
                trend = "stable"
        dimensions[dimension] = {
            "name": DIMENSIONS[dimension]["name"],
            "benchmark_count": len(items),
            "scored_count": len(scored),
            "passed_count": sum(1 for item in items if item["passed"]),
            "pass_rate": round(sum(1 for item in items if item["passed"]) / len(items), 4) if items else None,
            "mean_score": mean_score,
            "trend": trend,
            "score_delta_earlier_vs_later": delta,
            "evidence_count": sum(1 for item in items if item["has_evidence"]),
            "latest_cycle": items[-1]["cycle"] if items else None,
        }

    scored_dimensions = [item["mean_score"] for item in dimensions.values() if item["mean_score"] is not None]
    regressions = [key for key, item in dimensions.items() if item["trend"] == "regressing"]
    improvements = [key for key, item in dimensions.items() if item["trend"] == "improving"]
    return {
        "session_id": session_id,
        "cycles_with_data": len(rows),
        "benchmark_results_count": total_results,
        "evidence_count": evidence_count,
        "overall_mean_score": round(sum(scored_dimensions) / len(scored_dimensions), 4) if scored_dimensions else None,
        "improving_dimensions": improvements,
        "regressing_dimensions": regressions,
        "dimensions": dimensions,
        "interpretation": (
            "Показатели описывают только представленные результаты бенчмарков. "
            "Тренд вычисляется при наличии минимум четырёх оценённых наблюдений на измерение "
            "и не является доказательством общего или неограниченного интеллекта."
        ),
    }


def build_open_ended_improvement_plan(session_id: str = "default") -> dict:
    """Create bounded, evidence-driven improvement plans; never execute changes."""
    progress = build_open_ended_progress(session_id)
    plans = []
    for dimension, metrics in progress["dimensions"].items():
        scored_count = metrics["scored_count"]
        mean_score = metrics["mean_score"]
        pass_rate = metrics["pass_rate"]
        trend = metrics["trend"]
        weak_signals = []
        if trend == "regressing":
            weak_signals.append("measured_regression")
        if mean_score is not None and mean_score < 0.6:
            weak_signals.append("low_mean_score")
        if pass_rate is not None and pass_rate < 0.7:
            weak_signals.append("low_pass_rate")

        if scored_count == 0:
            status = "no_evidence"
            priority = "collect_evidence"
        elif scored_count < 4:
            status = "insufficient_evidence"
            priority = "high" if weak_signals else "collect_evidence"
        elif weak_signals:
            status = "weakness_detected"
            priority = "high" if "measured_regression" in weak_signals else "medium"
        else:
            continue

        definition = DIMENSIONS[dimension]
        plans.append({
            "dimension": dimension,
            "name": definition["name"],
            "status": status,
            "priority": priority,
            "signals": weak_signals,
            "observed_metrics": {
                "scored_count": scored_count,
                "mean_score": mean_score,
                "pass_rate": pass_rate,
                "trend": trend,
                "score_delta_earlier_vs_later": metrics["score_delta_earlier_vs_later"],
            },
            "objective": definition["goal"],
            "work_plan": [
                "Зафиксировать текущий baseline на воспроизводимом наборе задач.",
                "Разобрать ошибки и сформулировать проверяемую гипотезу улучшения.",
                "Провести ограниченный эксперимент вне production и записать фактические результаты.",
                "Проверить candidate на отдельном holdout-наборе, не использованном при разработке.",
                "Сравнить baseline и candidate на одинаковых тестах и отдельно на holdout.",
                "Отклонить изменение при ухудшении любой защитной метрики или недостатке доказательств.",
            ],
            "holdout_requirements": [
                "Независимые задания с другими формулировками и исходными данными.",
                "Эталон или заранее определённая рубрика оценки до запуска candidate.",
                "Результаты holdout не используются для настройки проверяемого candidate.",
            ],
            "acceptance_criteria": {
                "minimum_scored_observations_per_window": 4,
                "target_score_gain": 0.05,
                "maximum_allowed_regression_in_other_dimensions": 0.05,
                "require_baseline_and_candidate": True,
                "require_independent_holdout": True,
            },
            "execution": {
                "tests_executed": False,
                "source_changed": False,
                "model_weights_changed": False,
                "memory_changed": False,
                "production_changed": False,
                "human_approval_required_for_changes": True,
            },
        })

    plans.sort(key=lambda item: (
        {"high": 0, "medium": 1, "collect_evidence": 2}[item["priority"]],
        item["dimension"],
    ))
    return {
        "session_id": session_id,
        "plan_count": len(plans),
        "plans": plans,
        "summary": (
            "План показывает, какие измерения требуют дополнительной проверки или улучшения. "
            "Это не выполнение обучения и не доказательство роста интеллекта."
        ),
        "automatic_execution": False,
        "paid_services_required": False,
    }


def build_next_experiment_recommendation(session_id: str = "default") -> dict:
    """Choose the next measurable experiment from session-scoped evidence."""
    progress = build_open_ended_progress(session_id)
    plan = build_open_ended_improvement_plan(session_id)
    with connect() as db:
        rows = db.execute(
            "SELECT dimension, decision, report_json, created_at "
            "FROM open_ended_candidate_evaluations "
            "WHERE session_id = ? ORDER BY created_at DESC, id DESC LIMIT 100",
            (session_id,),
        ).fetchall()

    latest_evaluation = {}
    for row in rows:
        latest_evaluation.setdefault(row["dimension"], {
            "decision": row["decision"],
            "created_at": row["created_at"],
            "evaluation_id": json.loads(row["report_json"]).get("evaluation_id"),
        })

    plan_by_dimension = {item["dimension"]: item for item in plan["plans"]}
    candidates = []
    for dimension, metrics in progress["dimensions"].items():
        evaluation = latest_evaluation.get(dimension)
        weakness = plan_by_dimension.get(dimension)
        if evaluation and evaluation["decision"] == "rejected":
            rank, reason = 0, "candidate_rejected"
        elif metrics["trend"] == "regressing":
            rank, reason = 1, "measured_regression"
        elif weakness and weakness["priority"] == "high":
            rank, reason = 2, "high_priority_weakness"
        elif metrics["scored_count"] < 4:
            rank, reason = 3, "collect_more_evidence"
        elif weakness:
            rank, reason = 4, "measured_weakness"
        else:
            rank, reason = 5, "periodic_revalidation"
        candidates.append({
            "dimension": dimension,
            "rank": rank,
            "reason": reason,
            "metrics": metrics,
            "latest_candidate_evaluation": evaluation,
        })

    # Deterministic tie-break: least-tested dimension first, then stable key.
    candidates.sort(key=lambda item: (
        item["rank"],
        item["metrics"]["scored_count"],
        item["metrics"]["latest_cycle"] or 0,
        item["dimension"],
    ))
    chosen = candidates[0]
    definition = DIMENSIONS[chosen["dimension"]]
    return {
        "session_id": session_id,
        "recommendation": {
            "dimension": chosen["dimension"],
            "name": definition["name"],
            "reason": chosen["reason"],
            "objective": definition["goal"],
            "benchmark": definition["test"],
            "observed_gap": (
                f"Приоритетная проверка измерения {chosen['dimension']}: "
                f"{chosen['reason']}. Провести новый baseline и независимый holdout; "
                "не использовать holdout для настройки candidate."
            ),
            "observed_metrics": chosen["metrics"],
            "latest_candidate_evaluation": chosen["latest_candidate_evaluation"],
        },
        "selection_policy": [
            "Отклонённый candidate требует анализа причин.",
            "Измеренная регрессия имеет приоритет над плановой проверкой.",
            "Недостаток данных означает сбор доказательств, а не объявление слабости.",
            "При равном приоритете выбирается наименее проверенное измерение.",
        ],
        "all_dimensions_considered": len(candidates),
        "automatic_execution": False,
        "source_changed": False,
        "model_weights_changed": False,
        "memory_changed": False,
        "production_changed": False,
        "paid_services_required": False,
        "note": "Это рекомендация следующего эксперимента, а не обучение и не доказательство общего интеллекта.",
    }


def build_open_ended_diagnostics(session_id: str = "default") -> dict:
    """Derive reproducible failure patterns from this session's benchmark evidence."""
    init_open_ended_db()
    with connect() as db:
        cycle_rows = db.execute(
            "SELECT cycle_number, report_json, results_json "
            "FROM open_ended_intelligence_cycles WHERE session_id = ? "
            "ORDER BY cycle_number ASC",
            (session_id,),
        ).fetchall()
        evaluation_rows = db.execute(
            "SELECT dimension, decision, report_json, created_at "
            "FROM open_ended_candidate_evaluations WHERE session_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 100",
            (session_id,),
        ).fetchall()

    observations = {dimension: [] for dimension in DIMENSIONS}
    for row in cycle_rows:
        report = json.loads(row["report_json"])
        task_dimensions = {
            task["task_id"]: task.get("dimension")
            for task in report.get("frontier", [])
        }
        for result in json.loads(row["results_json"] or "[]"):
            dimension = task_dimensions.get(result.get("task_id"))
            if dimension not in observations:
                continue
            evidence = str(result.get("evidence") or "").strip()
            score = result.get("score")
            observations[dimension].append({
                "cycle": int(row["cycle_number"]),
                "task_id": result.get("task_id"),
                "passed": bool(result.get("passed")),
                "score": float(score) if score is not None else None,
                "has_evidence": bool(evidence),
            })

    latest_rejections = {}
    for row in evaluation_rows:
        if row["decision"] != "rejected":
            continue
        latest_rejections.setdefault(row["dimension"], {
            "created_at": row["created_at"],
            "reason_codes": json.loads(row["report_json"]).get("reason_codes", []),
        })

    priority_order = {
        "candidate_rejected": 0,
        "repeated_failures": 1,
        "pass_score_mismatch": 2,
        "low_scores": 3,
        "missing_evidence": 4,
        "insufficient_evidence": 5,
    }
    diagnostics = []
    for dimension, items in observations.items():
        failures = [item for item in items if not item["passed"]]
        scored = [item for item in items if item["score"] is not None]
        low_scores = [item for item in scored if item["score"] < 0.5]
        mismatches = [
            item for item in scored
            if item["passed"] != (item["score"] >= 0.5)
        ]
        missing_evidence = [item for item in items if not item["has_evidence"]]
        rejection = latest_rejections.get(dimension)

        patterns = []
        if rejection:
            patterns.append({
                "type": "candidate_rejected",
                "count": 1,
                "reason_codes": rejection["reason_codes"],
                "latest_at": rejection["created_at"],
            })
        if len(failures) >= 2:
            patterns.append({
                "type": "repeated_failures",
                "count": len(failures),
                "cycles": [item["cycle"] for item in failures],
                "task_ids": [item["task_id"] for item in failures],
            })
        if mismatches:
            patterns.append({
                "type": "pass_score_mismatch",
                "count": len(mismatches),
                "task_ids": [item["task_id"] for item in mismatches],
                "rule": "passed должен соответствовать score >= 0.5",
            })
        if low_scores:
            patterns.append({
                "type": "low_scores",
                "count": len(low_scores),
                "task_ids": [item["task_id"] for item in low_scores],
                "mean_score": round(sum(item["score"] for item in low_scores) / len(low_scores), 4),
            })
        if missing_evidence:
            patterns.append({
                "type": "missing_evidence",
                "count": len(missing_evidence),
                "task_ids": [item["task_id"] for item in missing_evidence],
            })
        if not patterns and items and len(scored) < 4:
            patterns.append({
                "type": "insufficient_evidence",
                "count": len(scored),
                "minimum_required": 4,
            })

        patterns.sort(key=lambda item: priority_order[item["type"]])
        hypothesis = None
        if patterns:
            pattern = patterns[0]
            pattern_type = pattern["type"]
            statements = {
                "candidate_rejected": (
                    "Отклонение candidate связано с указанными защитными критериями; "
                    "повторная проверка должна устранить каждый reason_code."
                ),
                "repeated_failures": (
                    "Сбой может быть связан с устойчивой трудностью в этом измерении, "
                    "а не с единичной неудачей."
                ),
                "pass_score_mismatch": (
                    "Несогласованность бинарного pass и числового score может указывать "
                    "на неодинаковое применение порога оценки."
                ),
                "low_scores": (
                    "Низкие оценки могут отражать недостаточную точность выполнения задач этого измерения."
                ),
                "missing_evidence": (
                    "Отсутствие доказательств может мешать воспроизводимой оценке результатов."
                ),
                "insufficient_evidence": (
                    "Наблюдений пока недостаточно, чтобы отличить устойчивую проблему от случайного результата."
                ),
            }
            hypothesis = {
                "id": f"{dimension}:{pattern_type}",
                "dimension": dimension,
                "pattern": pattern_type,
                "statement": statements[pattern_type],
                "test_plan": [
                    "Заранее зафиксировать не менее четырёх baseline-задач и рубрику оценки.",
                    "Проверить candidate на тех же задачах, не меняя критерии после просмотра результатов.",
                    "Проверить отдельный holdout минимум из четырёх новых задач.",
                    "Сравнить pass/score согласованность и все защитные метрики.",
                ],
                "falsification_criteria": [
                    "Паттерн не повторяется на независимом наборе задач.",
                    "Candidate не даёт улучшения минимум 0.05 на dev и holdout.",
                    "Любая защитная метрика ухудшается сверх установленных порогов.",
                ],
                "required_evidence": {
                    "minimum_dev_items": 4,
                    "minimum_holdout_items": 4,
                    "target_mean_score_gain": 0.05,
                    "pass_score_threshold": 0.5,
                    "independent_holdout_required": True,
                },
                "supporting_pattern": pattern,
                "execution": {
                    "tests_executed": False,
                    "candidate_executed": False,
                    "source_changed": False,
                    "model_weights_changed": False,
                    "memory_changed": False,
                    "production_changed": False,
                    "human_review_required": True,
                },
            }

        diagnostics.append({
            "dimension": dimension,
            "observation_count": len(items),
            "scored_count": len(scored),
            "failure_count": len(failures),
            "patterns": patterns,
            "next_hypothesis": hypothesis,
        })

    hypotheses = [
        item["next_hypothesis"] for item in diagnostics
        if item["next_hypothesis"] is not None
    ]
    hypotheses.sort(key=lambda item: (
        priority_order[item["pattern"]],
        -int(item["supporting_pattern"].get("count", 0)),
        item["dimension"],
    ))
    return {
        "session_id": session_id,
        "cycles_analyzed": len(cycle_rows),
        "dimensions_analyzed": len(DIMENSIONS),
        "hypothesis_count": len(hypotheses),
        "dimensions": diagnostics,
        "next_hypothesis": hypotheses[0] if hypotheses else None,
        "automatic_execution": False,
        "paid_services_required": False,
        "interpretation": (
            "Диагностика выявляет закономерности только в сохранённых benchmark-результатах. "
            "Корреляция не доказывает причину; каждая гипотеза требует независимой проверки."
        ),
    }


def build_next_open_ended_hypothesis(session_id: str = "default") -> dict:
    """Return the highest-priority deterministic hypothesis without executing it."""
    diagnostics = build_open_ended_diagnostics(session_id)
    return {
        "session_id": session_id,
        "hypothesis": diagnostics["next_hypothesis"],
        "hypotheses_considered": diagnostics["hypothesis_count"],
        "source": "session_scoped_benchmark_and_candidate_evaluation_history",
        "automatic_execution": False,
        "source_changed": False,
        "model_weights_changed": False,
        "memory_changed": False,
        "production_changed": False,
        "paid_services_required": False,
        "note": (
            "Гипотеза — проверяемое предположение, а не установленная причина. "
            "Для её проверки нужны baseline, независимый holdout и человеческая оценка."
        ),
    }


def record_open_ended_hypothesis(session_id: str = "default") -> dict:
    """Persist the current evidence-derived hypothesis for a durable review loop."""
    init_open_ended_db()
    hypothesis = build_next_open_ended_hypothesis(session_id)["hypothesis"]
    if hypothesis is None:
        raise HTTPException(
            status_code=409,
            detail="Недостаточно наблюдений для гипотезы. Сначала соберите benchmark-доказательства.",
        )
    hypothesis_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute(
            "INSERT INTO open_ended_hypothesis_history "
            "(id, session_id, dimension, pattern, hypothesis_json, decision, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'pending', ?)",
            (hypothesis_id, session_id, hypothesis["dimension"], hypothesis["pattern"],
             json.dumps(hypothesis, ensure_ascii=False), created_at),
        )
    return {
        "hypothesis_id": hypothesis_id,
        "session_id": session_id,
        "decision": "pending",
        "created_at": created_at,
        "hypothesis": hypothesis,
        "automatic_execution": False,
        "source_changed": False,
        "model_weights_changed": False,
        "production_changed": False,
    }


def list_open_ended_hypotheses(
    session_id: str = "default", limit: int = 20
) -> dict:
    """Return only the requesting session's persistent hypothesis decisions."""
    init_open_ended_db()
    with connect() as db:
        rows = db.execute(
            "SELECT id, dimension, pattern, hypothesis_json, decision, "
            "decision_evidence, created_at, decided_at "
            "FROM open_ended_hypothesis_history WHERE session_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {
        "session_id": session_id,
        "count": len(rows),
        "items": [{
            "hypothesis_id": row["id"],
            "dimension": row["dimension"],
            "pattern": row["pattern"],
            "hypothesis": json.loads(row["hypothesis_json"]),
            "decision": row["decision"],
            "decision_evidence": row["decision_evidence"],
            "created_at": row["created_at"],
            "decided_at": row["decided_at"],
        } for row in rows],
        "automatic_execution": False,
        "production_changed": False,
    }


def decide_open_ended_hypothesis(
    hypothesis_id: str, body: HypothesisDecisionIn
) -> dict:
    """Record an evidence-backed human decision; never apply a model/code change."""
    allowed = {"supported", "rejected", "inconclusive"}
    if body.decision not in allowed:
        raise HTTPException(
            status_code=400,
            detail="decision должен быть supported, rejected или inconclusive.",
        )
    init_open_ended_db()
    decided_at = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        # Make human decisions immutable under concurrency: lock before reading
        # and condition the final update on the pending state.
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT dimension, pattern, decision FROM open_ended_hypothesis_history "
            "WHERE id = ? AND session_id = ?",
            (hypothesis_id, body.session_id),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Гипотеза не найдена в этой сессии.")
        if row["decision"] != "pending":
            raise HTTPException(409, "Решение по этой гипотезе уже сохранено.")
        linked = db.execute(
            "SELECT decision FROM open_ended_candidate_evaluations "
            "WHERE session_id = ? AND json_extract(report_json, '$.hypothesis_id') = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (body.session_id, hypothesis_id),
        ).fetchone()
        # A human may reject a hypothesis using other documented evidence;
        # positive support must always be backed by a linked independent evaluation.
        if body.decision == "supported":
            if linked is None:
                raise HTTPException(409, "Сначала привяжите повторную оценку candidate к этой гипотезе.")
            if linked["decision"] != "eligible_for_human_review":
                raise HTTPException(409, "Гипотеза не подтверждена: последняя оценка candidate отклонена.")
        if body.decision == "rejected" and linked is not None and linked["decision"] != "rejected":
            raise HTTPException(409, "Для отклонения гипотезы последняя оценка должна быть отклонена.")
        updated = db.execute(
            "UPDATE open_ended_hypothesis_history SET decision = ?, "
            "decision_evidence = ?, decided_at = ? "
            "WHERE id = ? AND session_id = ? AND decision = 'pending'",
            (body.decision, body.evidence.strip(), decided_at, hypothesis_id, body.session_id),
        )
        if updated.rowcount != 1:
            raise HTTPException(409, "Решение по этой гипотезе уже сохранено.")
    return {
        "hypothesis_id": hypothesis_id,
        "session_id": body.session_id,
        "dimension": row["dimension"],
        "pattern": row["pattern"],
        "decision": body.decision,
        "decision_evidence": body.evidence.strip(),
        "decided_at": decided_at,
        "model_trained": False,
        "source_changed": False,
        "production_changed": False,
        "note": "Сохранён результат проверки; изменение модели требует отдельной контролируемой процедуры.",
    }


@router.post("/hypotheses/record", dependencies=[Depends(account_session_auth)])
def record_open_ended_hypothesis_endpoint(
    session_id: str = Query(default="default", min_length=1, max_length=128)
):
    return record_open_ended_hypothesis(session_id)


@router.get("/hypotheses/history", dependencies=[Depends(account_session_auth)])
def open_ended_hypothesis_history(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=20, ge=1, le=100),
):
    return list_open_ended_hypotheses(session_id, limit)


@router.post("/hypotheses/{hypothesis_id}/decision", dependencies=[Depends(account_session_auth)])
def open_ended_hypothesis_decision(
    hypothesis_id: str, body: HypothesisDecisionIn
):
    return decide_open_ended_hypothesis(hypothesis_id, body)


@router.get("/diagnostics", dependencies=[Depends(account_session_auth)])
def open_ended_diagnostics(
    session_id: str = Query(default="default", min_length=1, max_length=128)
):
    return build_open_ended_diagnostics(session_id)


@router.get("/next-hypothesis", dependencies=[Depends(account_session_auth)])
def next_open_ended_hypothesis(
    session_id: str = Query(default="default", min_length=1, max_length=128)
):
    return build_next_open_ended_hypothesis(session_id)



@router.get("/improvement-plan", dependencies=[Depends(account_session_auth)])
def open_ended_improvement_plan(
    session_id: str = Query(default="default", min_length=1, max_length=128)
):
    return build_open_ended_improvement_plan(session_id)


@router.get("/next-experiment", dependencies=[Depends(account_session_auth)])
def next_open_ended_experiment(
    session_id: str = Query(default="default", min_length=1, max_length=128)
):
    init_open_ended_db()
    return build_next_experiment_recommendation(session_id)


@router.post("/schedule-next-cycle", dependencies=[Depends(account_session_auth)])
def schedule_next_open_ended_cycle(
    session_id: str = Query(default="default", min_length=1, max_length=128)
):
    init_open_ended_db()
    recommendation = build_next_experiment_recommendation(session_id)["recommendation"]
    body = OpenEndedCycleIn(
        session_id=session_id,
        objective=(
            f"Следующий эксперимент: {recommendation['name']}. "
            f"{recommendation['objective']}"
        ),
        observed_gaps=[recommendation["observed_gap"]],
    )
    cycle = create_open_ended_cycle(body)
    return {
        "status": "cycle_scheduled",
        "selected_dimension": recommendation["dimension"],
        "selection_reason": recommendation["reason"],
        "recommendation": recommendation,
        "cycle": cycle,
        "tests_executed": False,
        "code_executed": False,
        "automatic_approval": False,
        "production_changed": False,
        "next_step": "Выполнить предложенные проверки отдельно и записать фактические результаты.",
    }


def _evaluation_summary(items: list[CandidateEvaluationItem]) -> dict:
    scores = [item.score for item in items]
    return {
        "count": len(items),
        "mean_score": round(sum(scores) / len(scores), 4),
        "pass_rate": round(sum(1 for item in items if item.passed) / len(items), 4),
        "task_ids": sorted(item.task_id for item in items),
    }


def build_candidate_evaluation(body: CandidateEvaluationIn) -> dict:
    """Compare a candidate on paired development and untouched holdout evidence."""
    if body.dimension not in DIMENSIONS:
        raise HTTPException(status_code=400, detail="Unknown capability dimension")

    groups = {
        "baseline": body.baseline,
        "candidate": body.candidate,
        "holdout_baseline": body.holdout_baseline,
        "holdout_candidate": body.holdout_candidate,
    }
    for name, items in groups.items():
        ids = [item.task_id for item in items]
        if len(ids) != len(set(ids)):
            raise HTTPException(status_code=400, detail=f"Duplicate task_id in {name}")
        if any(not item.evidence.strip() for item in items):
            raise HTTPException(status_code=400, detail=f"Evidence is required for every item in {name}")
        if any(not math.isfinite(item.score) or not 0.0 <= item.score <= 1.0 for item in items):
            raise HTTPException(status_code=400, detail=f"Scores in {name} must be finite numbers between 0 and 1")

    baseline_ids = {item.task_id for item in body.baseline}
    candidate_ids = {item.task_id for item in body.candidate}
    holdout_baseline_ids = {item.task_id for item in body.holdout_baseline}
    holdout_candidate_ids = {item.task_id for item in body.holdout_candidate}
    if baseline_ids != candidate_ids:
        raise HTTPException(status_code=400, detail="Baseline and candidate must use the same paired task IDs")
    if holdout_baseline_ids != holdout_candidate_ids:
        raise HTTPException(status_code=400, detail="Holdout baseline and candidate must use the same paired task IDs")
    if baseline_ids & holdout_baseline_ids:
        raise HTTPException(status_code=400, detail="Holdout task IDs must be independent from development task IDs")

    baseline = _evaluation_summary(body.baseline)
    candidate = _evaluation_summary(body.candidate)
    holdout_baseline = _evaluation_summary(body.holdout_baseline)
    holdout_candidate = _evaluation_summary(body.holdout_candidate)
    development_gain = round(candidate["mean_score"] - baseline["mean_score"], 4)
    holdout_gain = round(holdout_candidate["mean_score"] - holdout_baseline["mean_score"], 4)
    holdout_item_deltas = [
        round(next(item.score for item in body.holdout_candidate if item.task_id == base.task_id) - base.score, 4)
        for base in body.holdout_baseline
    ]
    worst_holdout_delta = min(holdout_item_deltas)
    reasons = []
    if development_gain < 0.05:
        reasons.append("development_gain_below_threshold")
    if holdout_gain < 0.05:
        reasons.append("independent_holdout_gain_below_threshold")
    if holdout_candidate["pass_rate"] < holdout_baseline["pass_rate"]:
        reasons.append("holdout_pass_rate_regressed")
    if worst_holdout_delta < -0.10:
        reasons.append("individual_holdout_regression_exceeded")

    eligible = not reasons
    return {
        "session_id": body.session_id,
        "dimension": body.dimension,
        "decision": "eligible_for_human_review" if eligible else "rejected",
        "reason_codes": reasons,
        "development": {
            "baseline": baseline,
            "candidate": candidate,
            "mean_score_gain": development_gain,
        },
        "independent_holdout": {
            "baseline": holdout_baseline,
            "candidate": holdout_candidate,
            "mean_score_gain": holdout_gain,
            "worst_task_score_delta": worst_holdout_delta,
        },
        "acceptance_criteria": {
            "minimum_items_per_comparison_set": 4,
            "minimum_development_gain": 0.05,
            "minimum_independent_holdout_gain": 0.05,
            "holdout_pass_rate_must_not_regress": True,
            "maximum_single_holdout_task_regression": 0.10,
        },
        "execution": {
            "candidate_executed": False,
            "source_changed": False,
            "model_weights_changed": False,
            "memory_changed": False,
            "production_changed": False,
            "automatic_approval": False,
            "human_approval_required": True,
        },
        "interpretation": (
            "Результат оценивает только переданные парные задания и доказательства. "
            "Допуск означает право на человеческое рассмотрение, а не автоматическое принятие или обучение."
        ),
    }


@router.post("/evaluate-candidate", dependencies=[Depends(account_session_auth)])
def evaluate_open_ended_candidate(body: CandidateEvaluationIn):
    init_open_ended_db()
    report = build_candidate_evaluation(body)
    report["hypothesis_id"] = body.hypothesis_id
    evaluation_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    report["evaluation_id"] = evaluation_id
    report["created_at"] = created_at
    with connect() as db:
        # Serialize the hypothesis state check with the final evaluation insert.
        # Otherwise a concurrent human decision could close the hypothesis after
        # validation but before this linked evaluation is persisted.
        db.execute("BEGIN IMMEDIATE")
        if body.hypothesis_id:
            hypothesis = db.execute(
                "SELECT dimension, decision FROM open_ended_hypothesis_history "
                "WHERE id = ? AND session_id = ?",
                (body.hypothesis_id, body.session_id),
            ).fetchone()
            if hypothesis is None:
                raise HTTPException(404, "Гипотеза не найдена в этой сессии.")
            if hypothesis["decision"] != "pending":
                raise HTTPException(409, "Нельзя привязать оценку к уже закрытой гипотезе.")
            if hypothesis["dimension"] != body.dimension:
                raise HTTPException(400, "Измерение оценки должно совпадать с измерением гипотезы.")
        db.execute(
            "INSERT INTO open_ended_candidate_evaluations "
            "(id, session_id, dimension, decision, report_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (evaluation_id, body.session_id, body.dimension, report["decision"],
             json.dumps(report, ensure_ascii=False), created_at),
        )
    return report


@router.get("/candidate-evaluations", dependencies=[Depends(account_session_auth)])
def open_ended_candidate_evaluations(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=20, ge=1, le=100),
):
    init_open_ended_db()
    with connect() as db:
        rows = db.execute(
            "SELECT id, dimension, decision, report_json, created_at "
            "FROM open_ended_candidate_evaluations "
            "WHERE session_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return {
        "session_id": session_id,
        "count": len(rows),
        "items": [
            {
                "evaluation_id": row["id"],
                "dimension": row["dimension"],
                "decision": row["decision"],
                "created_at": row["created_at"],
                "report": json.loads(row["report_json"]),
            }
            for row in rows
        ],
        "automatic_approval": False,
        "note": "Журнал содержит только результаты проверки. Он не применяет изменения и изолирован по session_id.",
    }


@router.get("/progress", dependencies=[Depends(account_session_auth)])
def open_ended_progress(session_id: str = Query(default="default", min_length=1, max_length=128)):
    return build_open_ended_progress(session_id)


def build_open_ended_status(session_id: str = "default") -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT COUNT(*) AS cycles, MAX(cycle_number) AS latest "
            "FROM open_ended_intelligence_cycles WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        result_count = db.execute(
            "SELECT COUNT(*) AS total FROM open_ended_intelligence_cycles "
            "WHERE session_id = ? AND results_json != '[]'",
            (session_id,),
        ).fetchone()
    return {
        "engine": "VERSAL OPEN-ENDED CAPABILITY GROWTH",
        "version": "1.0.0",
        "session_id": session_id,
        "cycles_completed": int(row["cycles"] or 0),
        "latest_cycle": int(row["latest"] or 0),
        "cycles_with_benchmark_results": int(result_count["total"] or 0),
        "dimensions": [
            {"id": key, "name": value["name"]}
            for key, value in DIMENSIONS.items()
        ],
        "development_model": "repeatable_evidence_led_cycles",
        "fixed_total_cycle_limit": None,
        "max_tasks_per_cycle": MAX_TASKS_PER_CYCLE,
        "claims": {
            "general_intelligence_proven": False,
            "unbounded_intelligence_proven": False,
            "consciousness_proven": False,
            "capability_growth_can_be_tested": True,
        },
        "autonomy": {
            "automatic_code_execution": False,
            "automatic_source_changes": False,
            "automatic_model_weight_training": False,
            "automatic_production_promotion": False,
            "provider_calls": 0,
            "paid_services_required": False,
            "human_review_required_for_changes": True,
        },
        "note": (
            "Нет заданного общего количества циклов, но каждый запуск ограничен. "
            "Планирование экспериментов само по себе не является измеренным ростом интеллекта."
        ),
    }


@router.get("/status", dependencies=[Depends(account_session_auth)])
def open_ended_status(session_id: str = Query(default="default", min_length=1, max_length=128)):
    init_open_ended_db()
    return build_open_ended_status(session_id)


@router.post("/cycle", dependencies=[Depends(account_session_auth)])
def create_open_ended_cycle(body: OpenEndedCycleIn):
    init_open_ended_db()
    with connect() as db:
        # Serialize cycle-number allocation and insertion. Without acquiring the
        # write lock first, concurrent requests can read the same MAX(cycle_number).
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT COALESCE(MAX(cycle_number), 0) AS latest "
            "FROM open_ended_intelligence_cycles WHERE session_id = ?",
            (body.session_id,),
        ).fetchone()
        cycle_number = int(row["latest"] or 0) + 1
        cycle_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        tasks = _build_frontier(body.objective, body.observed_gaps, cycle_number)
        report = {
            "cycle_id": cycle_id,
            "cycle_number": cycle_number,
            "objective": body.objective,
            "frontier": tasks,
            "frontier_size": len(tasks),
            "observed_gaps": [_clean_gap(item) for item in body.observed_gaps if _clean_gap(item)],
            "new_capabilities_created": False,
            "benchmark_results_recorded": False,
            "interpretation": "Это пакет будущих проверок, а не доказательство улучшения.",
        }
        db.execute(
            "INSERT INTO open_ended_intelligence_cycles "
            "(id, session_id, cycle_number, objective, report_json, results_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, '[]', ?, ?)",
            (cycle_id, body.session_id, cycle_number, body.objective,
             json.dumps(report, ensure_ascii=False), now, now),
        )
    return {
        "status": "frontier_created",
        **report,
        "provider_calls": 0,
        "code_executed": False,
        "memory_changed": False,
        "model_weights_changed": False,
        "production_changed": False,
        "next_step": "Запустить независимые тесты и записать их фактические результаты через /results.",
    }


@router.post("/cycle/{cycle_id}/results", dependencies=[Depends(account_session_auth)])
def record_open_ended_results(cycle_id: str, body: OpenEndedResultsIn):
    init_open_ended_db()
    with connect() as db:
        # Serialize read-merge-write so simultaneous submissions for different
        # tasks cannot overwrite one another's previously recorded results.
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT report_json, results_json FROM open_ended_intelligence_cycles "
            "WHERE id = ? AND session_id = ?",
            (cycle_id, body.session_id),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Цикл не найден в этой сессии.")
        report = json.loads(row["report_json"])
        allowed = {item["task_id"] for item in report.get("frontier", [])}
        submitted = [item.model_dump() for item in body.results]
        if len({item["task_id"] for item in submitted}) != len(submitted):
            raise HTTPException(400, "Повторяющиеся task_id в одном наборе результатов.")
        unknown = sorted({item["task_id"] for item in submitted} - allowed)
        if unknown:
            raise HTTPException(400, "Результат содержит неизвестные task_id.")
        existing = json.loads(row["results_json"] or "[]")
        merged = {item["task_id"]: item for item in existing}
        for item in submitted:
            merged[item["task_id"]] = item
        values = list(merged.values())
        now = datetime.now(timezone.utc).isoformat()
        db.execute(
            "UPDATE open_ended_intelligence_cycles SET results_json = ?, updated_at = ? "
            "WHERE id = ? AND session_id = ?",
            (json.dumps(values, ensure_ascii=False), now, cycle_id, body.session_id),
        )
    passed = sum(1 for item in values if item["passed"])
    scored = [item["score"] for item in values if item["score"] is not None]
    return {
        "cycle_id": cycle_id,
        "results_recorded": len(submitted),
        "total_recorded_for_cycle": len(values),
        "passed": passed,
        "failed": len(values) - passed,
        "mean_score_of_scored_items": round(sum(scored) / len(scored), 4) if scored else None,
        "score_scope": "only submitted benchmark items; not a general-intelligence score",
        "evidence_supplied": sum(1 for item in values if item["evidence"].strip()),
        "automatic_skill_unlock": False,
        "automatic_model_training": False,
        "production_changed": False,
    }


@router.get("/history", dependencies=[Depends(account_session_auth)])
def open_ended_history(
    session_id: str = Query(default="default", min_length=1, max_length=128),
    limit: int = Query(default=10, ge=1, le=50),
):
    init_open_ended_db()
    with connect() as db:
        rows = db.execute(
            "SELECT id, cycle_number, objective, report_json, results_json, created_at, updated_at "
            "FROM open_ended_intelligence_cycles WHERE session_id = ? "
            "ORDER BY cycle_number DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    items = []
    for row in rows:
        report = json.loads(row["report_json"])
        results = json.loads(row["results_json"] or "[]")
        items.append({
            "cycle_id": row["id"],
            "cycle_number": row["cycle_number"],
            "objective": row["objective"],
            "frontier_size": report.get("frontier_size", 0),
            "results_recorded": len(results),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        })
    return {"items": items, "count": len(items)}
