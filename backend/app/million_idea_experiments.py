"""Deterministic, bounded experiment planning and paired evaluation for VERSAL.

This module does not train neural-network weights or call a model provider. It
creates reproducible experiment batches from the million-idea catalog and scores
caller-supplied baseline/candidate outputs. Model execution remains an explicit,
separately configured step.
"""
from __future__ import annotations

import random
from typing import Iterable

from .advanced_intelligence import (
    CORES,
    IDEA_VALIDATION_LENSES,
    MILLION_IDEA_TOTAL,
    REASONING_METHODS,
)

MAX_BATCH_SIZE = 1000
MIN_HOLDOUT_CASES = 4
DEFAULT_MIN_IMPROVEMENT = 0.05


def plan_experiment_batch(count: int = 100, seed: int = 17) -> dict:
    """Create a stable, stratified sample without materializing the full catalog."""
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_BATCH_SIZE:
        raise ValueError(f"count must be between 1 and {MAX_BATCH_SIZE}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")

    rng = random.Random(seed)
    core_count = len(CORES)
    lens_count = len(IDEA_VALIDATION_LENSES)
    method_count = len(REASONING_METHODS)
    pair_count = method_count * method_count
    items = []
    seen = set()

    for slot in range(count):
        # A co-prime stride gives broad core/lens coverage in every 25-item block.
        core_index = slot % core_count
        lens_index = (slot * 7 + seed) % lens_count
        pair_index = rng.randrange(pair_count)
        ordinal = core_index * lens_count * pair_count + lens_index * pair_count + pair_index
        if ordinal in seen:
            # Collision-free fallback remains deterministic and bounded.
            pair_index = (pair_index + slot + 1) % pair_count
            ordinal = core_index * lens_count * pair_count + lens_index * pair_count + pair_index
        seen.add(ordinal)
        first_index, second_index = divmod(pair_index, method_count)
        core = CORES[core_index]
        lens = IDEA_VALIDATION_LENSES[lens_index]
        first = REASONING_METHODS[first_index]
        second = REASONING_METHODS[second_index]
        items.append({
            "idea_id": f"idea-{ordinal:07d}",
            "ordinal": ordinal + 1,
            "core_id": core["key"],
            "core": core["name"],
            "method_chain": [first[0], second[0]],
            "validation_lens": lens[0],
            "proposal": (
                f"В направлении «{core['name']}» применить «{first[1]}», затем "
                f"«{second[1]}»; проверка: {lens[2]}"
            ),
            "status": "experiment_configuration",
            "trained_model": False,
        })

    return {
        "catalog_total": MILLION_IDEA_TOTAL,
        "batch_size": len(items),
        "seed": seed,
        "sampling": "deterministic_stratified_core_lens",
        "items": items,
        "model_weights_changed": False,
        "model_provider_called": False,
        "note": "Это выборка конфигураций экспериментов, а не обучение нейросетей.",
    }


def _index_results(results: Iterable[dict], label: str) -> dict[str, dict]:
    indexed = {}
    for item in results:
        task_id = str(item.get("task_id", "")).strip()
        if not task_id:
            raise ValueError(f"{label} contains an empty task_id")
        if task_id in indexed:
            raise ValueError(f"{label} contains duplicate task_id: {task_id}")
        score = item.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 1:
            raise ValueError(f"{label} has an invalid score for task {task_id}")
        if not isinstance(item.get("passed"), bool):
            raise ValueError(f"{label} has an invalid passed flag for task {task_id}")
        indexed[task_id] = {"score": float(score), "passed": item["passed"]}
    if not indexed:
        raise ValueError(f"{label} must contain at least one result")
    return indexed


def compare_paired_results(
    baseline: Iterable[dict],
    candidate: Iterable[dict],
    *,
    min_improvement: float = DEFAULT_MIN_IMPROVEMENT,
) -> dict:
    """Compare identical task sets and return an evidence-gated decision."""
    if isinstance(min_improvement, bool) or not isinstance(min_improvement, (int, float)):
        raise ValueError("min_improvement must be numeric")
    if not 0 <= min_improvement <= 1:
        raise ValueError("min_improvement must be between 0 and 1")

    base = _index_results(baseline, "baseline")
    trial = _index_results(candidate, "candidate")
    if set(base) != set(trial):
        raise ValueError("baseline and candidate must contain identical task_id sets")

    task_ids = sorted(base)
    baseline_mean = sum(base[key]["score"] for key in task_ids) / len(task_ids)
    candidate_mean = sum(trial[key]["score"] for key in task_ids) / len(task_ids)
    baseline_pass_rate = sum(base[key]["passed"] for key in task_ids) / len(task_ids)
    candidate_pass_rate = sum(trial[key]["passed"] for key in task_ids) / len(task_ids)
    score_delta = candidate_mean - baseline_mean
    pass_delta = candidate_pass_rate - baseline_pass_rate
    passed = score_delta >= min_improvement and pass_delta >= 0

    return {
        "task_count": len(task_ids),
        "baseline_mean_score": round(baseline_mean, 6),
        "candidate_mean_score": round(candidate_mean, 6),
        "score_delta": round(score_delta, 6),
        "baseline_pass_rate": round(baseline_pass_rate, 6),
        "candidate_pass_rate": round(candidate_pass_rate, 6),
        "pass_rate_delta": round(pass_delta, 6),
        "decision": "eligible_for_holdout" if passed else "reject_or_revise",
        "thresholds": {
            "minimum_score_improvement": float(min_improvement),
            "no_pass_rate_regression": True,
        },
        "automatic_promotion": False,
        "model_weights_changed": False,
        "evidence_origin": "caller_supplied_paired_results",
        "evidence_independently_verified": False,
    }


def compare_with_holdout(
    baseline: Iterable[dict],
    candidate: Iterable[dict],
    holdout_baseline: Iterable[dict],
    holdout_candidate: Iterable[dict],
    *,
    min_improvement: float = DEFAULT_MIN_IMPROVEMENT,
) -> dict:
    """Require the same improvement gate on development and untouched holdout sets."""
    development = compare_paired_results(
        baseline, candidate, min_improvement=min_improvement
    )
    holdout = compare_paired_results(
        holdout_baseline, holdout_candidate, min_improvement=min_improvement
    )
    eligible = (
        development["decision"] == "eligible_for_holdout"
        and holdout["decision"] == "eligible_for_holdout"
    )
    return {
        "development": development,
        "holdout": holdout,
        "decision": "eligible_for_human_review" if eligible else "reject_or_revise",
        "automatic_promotion": False,
        "model_weights_changed": False,
        "note": (
            "Порог пройден на парных development и holdout результатах; "
            "происхождение данных всё равно требует независимой проверки человеком."
            if eligible else
            "Кандидат не прошёл оба пороговых сравнения; продвижение запрещено."
        ),
    }
