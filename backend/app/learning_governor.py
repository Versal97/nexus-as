"""Safety governor for bounded, local VERSAL learning experiments.

This layer enables repeatable self-checks without provider calls, model-weight
training, source-code mutation, or automatic promotion of behavior changes.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth
from .self_learning import ReflectIn, run_learning_experiment

router = APIRouter(prefix="/v1/learning-governor", tags=["learning-governor"])


class LearningCycleIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)


def build_governor_report(experiment: dict) -> dict:
    """Convert a local regression result into a conservative next-step decision."""
    passed = experiment.get("passed")
    total = experiment.get("total")
    score = experiment.get("score")
    valid = (
        isinstance(passed, int) and not isinstance(passed, bool)
        and isinstance(total, int) and not isinstance(total, bool)
        and total >= 1 and 0 <= passed <= total
        and isinstance(score, (int, float)) and not isinstance(score, bool)
        and 0 <= score <= 1
    )
    complete = valid and passed == total and score == 1.0
    return {
        "engine": "VERSAL SAFE LEARNING GOVERNOR",
        "decision": "eligible_for_review" if complete else "hold_for_investigation",
        "experiment_valid": valid,
        "passed": passed if valid else 0,
        "total": total if valid else 0,
        "score": score if valid else 0.0,
        "automatic_promotion": False,
        "production_behavior_changed": False,
        "model_weights_changed": False,
        "source_code_changed": False,
        "provider_calls": 0,
        "next_step": (
            "Результат допускается к отдельной проверке; автоматического включения нет."
            if complete else
            "Остановить продвижение кандидатов и разобрать проваленные проверки."
        ),
        "limitations": [
            "Цикл выполняет локальные регрессионные проверки, а не обучает базовую модель.",
            "Полный проход тестов не доказывает фактическую истинность ответов.",
            "Изменения поведения остаются отдельными кандидатами и требуют ручного одобрения.",
        ],
    }


@router.get("/status", dependencies=[Depends(auth)])
def learning_governor_status():
    """Expose the exact autonomy boundary; safe local experiments are opt-in per call."""
    return {
        "engine": "VERSAL SAFE LEARNING GOVERNOR",
        "mode": "bounded_autonomous_experimentation",
        "available": True,
        "local_regression_cycles": True,
        "automatic_observation_or_background_loop": False,
        "provider_calls": 0,
        "paid_services_enabled": False,
        "automatic_model_training": False,
        "automatic_code_changes": False,
        "automatic_promotion": False,
        "human_review_required_for_behavior_changes": True,
        "rollback": "available_through_session_scoped_learning_versions",
        "production_behavior_changed": False,
        "note": "Система может самостоятельно запускать локальные проверки по запросу, но не меняет рабочее поведение без отдельного одобрения.",
    }


@router.post("/cycle", dependencies=[Depends(auth)])
def run_governed_learning_cycle(body: LearningCycleIn):
    """Run the existing deterministic, provider-free regression suite."""
    experiment = run_learning_experiment(ReflectIn(session_id=body.session_id))
    return {
        "experiment": experiment,
        "governor": build_governor_report(experiment),
    }
