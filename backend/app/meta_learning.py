"""VERSAL Meta-Learning v1.1: uncertainty-aware selection of reasoning strategies.

Uses aggregate evaluation metrics only. It never reads raw conversations or updates
foundation-model weights. Conservative ranking exposes run-to-run spread rather
than treating a small average-score lead as certain.
"""
from __future__ import annotations

import json
import math
import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/meta-learning", tags=["meta-learning"])
_STRATEGY = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
_DIMENSIONS = {"accuracy", "relevance", "clarity", "reasoning", "safety", "latency"}


class LearningObservationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    strategy_id: str = Field(min_length=1, max_length=48)
    scores: dict[str, float] = Field(min_length=1, max_length=6)
    sample_count: int = Field(default=1, ge=1, le=1000)
    evaluation_source: Literal["benchmark", "human_review", "synthetic_test"] = "benchmark"
    dataset_fingerprint: str | None = Field(default=None, max_length=128)


class RecommendationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    minimum_observations: int = Field(default=3, ge=1, le=100)
    baseline_strategy_id: str | None = Field(default=None, max_length=48)


def init_meta_learning_db():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS meta_learning_observations(
            id TEXT PRIMARY KEY,session_id TEXT NOT NULL,strategy_id TEXT NOT NULL,
            scores_json TEXT NOT NULL,sample_count INTEGER NOT NULL,evaluation_source TEXT NOT NULL,
            dataset_fingerprint TEXT,created_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS meta_learning_session_strategy ON meta_learning_observations(session_id,strategy_id,created_at)")


def record_observation(body: LearningObservationIn):
    strategy = body.strategy_id.strip().casefold()
    if not _STRATEGY.fullmatch(strategy):
        raise HTTPException(422, "Недопустимый идентификатор стратегии.")
    scores = {}
    for key, value in body.scores.items():
        name = key.strip().casefold()
        if name not in _DIMENSIONS or not math.isfinite(float(value)) or not 0 <= value <= 100:
            raise HTTPException(422, "Допустимы только известные конечные показатели от 0 до 100.")
        scores[name] = round(float(value), 3)
    record_id = str(uuid.uuid4())
    created = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute(
            "INSERT INTO meta_learning_observations(id,session_id,strategy_id,scores_json,sample_count,evaluation_source,dataset_fingerprint,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (record_id, body.session_id, strategy, json.dumps(scores, sort_keys=True),
             body.sample_count, body.evaluation_source, body.dataset_fingerprint, created),
        )
    return {
        "id": record_id, "recorded": True, "strategy_id": strategy,
        "metrics": sorted(scores), "raw_conversation_stored": False,
        "model_weights_changed": False,
    }


def _row_quality_score(scores: dict) -> float | None:
    quality = [scores[key] for key in ("accuracy", "relevance", "clarity", "reasoning") if key in scores]
    if not quality:
        return None
    score = sum(quality) / len(quality)
    if scores.get("safety", 100.0) < 70:
        score = min(score, 49.0)
    if "latency" in scores:
        score = score * 0.9 + (100.0 - scores["latency"]) * 0.1
    return score


def _spread(values: list[float]) -> dict:
    """Describe variation between submitted evaluation runs, not within-run samples."""
    if not values:
        return {"run_score_stddev": None, "standard_error": None, "runs": 0}
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    stddev = math.sqrt(variance)
    return {
        "run_score_stddev": round(stddev, 3),
        "standard_error": round(stddev / math.sqrt(len(values)), 3),
        "runs": len(values),
    }


def recommend_strategy(body: RecommendationIn):
    with connect() as db:
        rows = db.execute(
            "SELECT strategy_id,scores_json,sample_count,evaluation_source,dataset_fingerprint,created_at "
            "FROM meta_learning_observations WHERE session_id=? ORDER BY created_at DESC LIMIT 1000",
            (body.session_id,),
        ).fetchall()

    aggregates = defaultdict(lambda: {
        "weighted": defaultdict(float), "weights": defaultdict(int),
        "observations": 0, "samples": 0, "sources": set(),
        "fingerprints": set(), "run_scores": [],
    })
    for row in rows:
        try:
            scores = json.loads(row["scores_json"])
        except (TypeError, ValueError):
            continue
        if not isinstance(scores, dict):
            continue
        clean = {}
        for dimension, score in scores.items():
            if dimension in _DIMENSIONS and isinstance(score, (int, float)) and not isinstance(score, bool) and math.isfinite(score) and 0 <= score <= 100:
                clean[dimension] = float(score)
        item = aggregates[row["strategy_id"]]
        item["observations"] += 1
        item["samples"] += int(row["sample_count"])
        item["sources"].add(row["evaluation_source"])
        if row["dataset_fingerprint"]:
            item["fingerprints"].add(str(row["dataset_fingerprint"]))
        run_score = _row_quality_score(clean)
        if run_score is not None:
            item["run_scores"].append(run_score)
        for dimension, score in clean.items():
            item["weighted"][dimension] += score * int(row["sample_count"])
            item["weights"][dimension] += int(row["sample_count"])

    strategies = []
    for strategy_id, item in aggregates.items():
        metrics = {
            key: round(item["weighted"][key] / item["weights"][key], 2)
            for key in item["weights"]
        }
        mean_score = _row_quality_score(metrics)
        if mean_score is None:
            continue
        spread = _spread(item["run_scores"])
        # A conservative score penalizes unstable results. This is a ranking
        # heuristic, not a calibrated confidence interval or significance test.
        conservative = mean_score - (spread["standard_error"] or 0.0)
        strategies.append({
            "strategy_id": strategy_id,
            "score": round(mean_score, 2),
            "conservative_score": round(conservative, 2),
            "metrics": metrics,
            "observations": item["observations"],
            "samples": item["samples"],
            "evaluation_sources": sorted(item["sources"]),
            "dataset_fingerprints": sorted(item["fingerprints"]),
            "evaluation_stability": spread,
        })

    strategies.sort(key=lambda item: (-item["conservative_score"], -item["score"], item["strategy_id"]))
    enough = [item for item in strategies if item["observations"] >= body.minimum_observations]
    baseline = next((item for item in strategies if item["strategy_id"] == body.baseline_strategy_id), None) if body.baseline_strategy_id else None

    if not enough:
        return {
            "status": "insufficient_data", "recommended_strategy": None,
            "strategies": strategies, "baseline": baseline,
            "promotion_allowed": False, "automatic_change": False,
            "reason": f"Нужно минимум {body.minimum_observations} наблюдения на стратегию.",
        }

    best = enough[0]
    comparability = "not_assessed"
    comparable = None
    if baseline:
        best_sets = set(best["dataset_fingerprints"])
        baseline_sets = set(baseline["dataset_fingerprints"])
        if best_sets and baseline_sets:
            comparable = best_sets == baseline_sets
            comparability = "same_declared_datasets" if comparable else "different_declared_datasets"
        elif not best_sets and not baseline_sets:
            comparability = "dataset_fingerprints_missing"
        else:
            comparable = False
            comparability = "incomplete_dataset_fingerprints"

    return {
        "status": "recommendation_ready",
        "recommended_strategy": best,
        "strategies": strategies,
        "baseline": baseline,
        "score_delta_vs_baseline": round(best["score"] - baseline["score"], 2) if baseline else None,
        "dataset_comparability": comparability,
        "baseline_comparable": comparable,
        "promotion_allowed": False,
        "automatic_change": False,
        "human_review_required": True,
        "method": "sample_weighted_metrics_with_run_variance_penalty",
        "interpretation": (
            "Рейтинг учитывает разброс между оценочными запусками; стандартная ошибка — описательная, "
            "не калиброванный доверительный интервал и не доказательство статистической значимости."
        ),
        "limitations": [
            "Оцениваются только переданные агрегированные метрики; исходные диалоги не читаются.",
            "Разброс считается между записями оценок, а не между отдельными примерами внутри sample_count.",
            "Сравнение стратегий требует одинаковых наборов данных; несовпадающие или отсутствующие отпечатки отмечаются.",
            "Система выбирает только среди заранее названных стратегий и не обновляет веса модели.",
        ],
    }


@router.post("/observations", dependencies=[Depends(auth)])
def add_observation(body: LearningObservationIn):
    return record_observation(body)


@router.post("/recommendation", dependencies=[Depends(auth)])
def get_recommendation(body: RecommendationIn):
    return recommend_strategy(body)


@router.get("/status", dependencies=[Depends(auth)])
def meta_learning_status(session_id: str = Query(default="default", min_length=1, max_length=128)):
    with connect() as db:
        row = db.execute(
            "SELECT COUNT(*) AS observations,COUNT(DISTINCT strategy_id) AS strategies "
            "FROM meta_learning_observations WHERE session_id=?", (session_id,)
        ).fetchone()
    return {
        "engine": "VERSAL META-LEARNING", "version": "1.1.0", "state": "ready",
        "observations": row["observations"] or 0, "strategies": row["strategies"] or 0,
        "uses_aggregate_metrics_only": True, "updates_model_weights": False,
        "automatic_promotion": False, "uncertainty_aware_ranking": True,
    }
