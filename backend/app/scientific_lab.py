"""VERSAL Scientific Modeling & Hypothesis Lab.

Deterministic, bounded scenario modeling built on the safe expression evaluator.
No arbitrary code execution, provider calls, memory writes, or production changes.
"""
from __future__ import annotations

import math
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator, model_validator

from .reasoning_lab import evaluate_expression
from .security import auth

router = APIRouter(prefix="/v1/scientific-lab", tags=["scientific-modeling"])

MAX_ABS_VALUE = 1e100
MAX_OUTPUTS = 12
MAX_SCENARIOS = 10
MAX_VARIABLES = 30


class ScenarioIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    overrides: dict[str, float] = Field(default_factory=dict, max_length=MAX_VARIABLES)

    @field_validator("overrides")
    @classmethod
    def finite_overrides(cls, values):
        for name, value in values.items():
            if not name.isidentifier() or name.startswith("_"):
                raise ValueError("Имена параметров должны быть обычными идентификаторами.")
            if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
                raise ValueError("Значения параметров должны быть конечными и ограниченными.")
        return values


class SimulationIn(BaseModel):
    variables: dict[str, float] = Field(min_length=1, max_length=MAX_VARIABLES)
    outputs: dict[str, str] = Field(min_length=1, max_length=MAX_OUTPUTS)
    scenarios: list[ScenarioIn] = Field(default_factory=list, max_length=MAX_SCENARIOS)
    sensitivity_pct: float = Field(default=0.1, gt=0, le=0.5)
    actuals: dict[str, float] = Field(default_factory=dict, max_length=MAX_OUTPUTS)

    @field_validator("variables")
    @classmethod
    def finite_variables(cls, values):
        for name, value in values.items():
            if not name.isidentifier() or name.startswith("_"):
                raise ValueError("Имена параметров должны быть обычными идентификаторами.")
            if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
                raise ValueError("Значения параметров должны быть конечными и ограниченными.")
        return values

    @field_validator("outputs")
    @classmethod
    def valid_outputs(cls, values):
        for name, expression in values.items():
            if not name.isidentifier() or name.startswith("_"):
                raise ValueError("Имена выходных показателей должны быть идентификаторами.")
            if not expression.strip() or len(expression) > 500:
                raise ValueError("Формула должна содержать от 1 до 500 символов.")
        return values

    @field_validator("actuals")
    @classmethod
    def finite_actuals(cls, values):
        for value in values.values():
            if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
                raise ValueError("Фактические значения должны быть конечными и ограниченными.")
        return values

    @model_validator(mode="after")
    def validate_references(self):
        names = [scenario.name for scenario in self.scenarios]
        if len(names) != len(set(names)):
            raise ValueError("Названия сценариев должны быть уникальными.")
        for scenario in self.scenarios:
            unknown = set(scenario.overrides) - set(self.variables)
            if unknown:
                raise ValueError("Сценарий содержит неизвестные параметры: " + ", ".join(sorted(unknown)))
        unknown_actuals = set(self.actuals) - set(self.outputs)
        if unknown_actuals:
            raise ValueError("Фактические значения ссылаются на неизвестные выходы: " + ", ".join(sorted(unknown_actuals)))
        return self


def _evaluate_outputs(outputs: dict[str, str], variables: dict[str, float]) -> dict[str, float]:
    result = {}
    for name, expression in outputs.items():
        value = evaluate_expression(expression, variables)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Выход '" + name + "' должен быть числовым.")
        if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
            raise ValueError("Выход '" + name + "' вне допустимого числового диапазона.")
        result[name] = float(value)
    return result


def _sensitivity(outputs: dict[str, str], variables: dict[str, float], baseline: dict[str, float], pct: float) -> list[dict[str, Any]]:
    rows = []
    for variable, original in variables.items():
        step = max(abs(original) * pct, pct)
        lower = dict(variables)
        upper = dict(variables)
        lower[variable] = original - step
        upper[variable] = original + step
        try:
            low_values = _evaluate_outputs(outputs, lower)
            high_values = _evaluate_outputs(outputs, upper)
            for output, base_value in baseline.items():
                low_delta = low_values[output] - base_value
                high_delta = high_values[output] - base_value
                rows.append({
                    "parameter": variable,
                    "output": output,
                    "step": step,
                    "lower_value": low_values[output],
                    "upper_value": high_values[output],
                    "lower_delta": low_delta,
                    "upper_delta": high_delta,
                    "max_absolute_effect": max(abs(low_delta), abs(high_delta)),
                    "relative_effect": (
                        max(abs(low_delta), abs(high_delta)) / abs(base_value)
                        if base_value != 0 else None
                    ),
                })
        except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
            rows.append({"parameter": variable, "output": None, "step": step,
                         "status": "not_evaluable", "reason": str(exc)[:200]})
    return rows


def _error_metrics(predictions: dict[str, float], actuals: dict[str, float]) -> dict[str, Any] | None:
    if not actuals:
        return None
    errors = {name: predictions[name] - actual for name, actual in actuals.items()}
    absolute = [abs(error) for error in errors.values()]
    squared = [error * error for error in errors.values()]
    percentage = [
        abs(errors[name]) / abs(actual) * 100
        for name, actual in actuals.items() if actual != 0
    ]
    return {
        "compared_outputs": len(errors),
        "errors": errors,
        "mae": sum(absolute) / len(absolute),
        "rmse": math.sqrt(sum(squared) / len(squared)),
        "mape_percent": sum(percentage) / len(percentage) if percentage else None,
        "zero_actuals_excluded_from_mape": len(errors) - len(percentage),
    }


@router.get("/status", dependencies=[Depends(auth)])
def scientific_lab_status():
    return {
        "engine": "VERSAL SCIENTIFIC MODELING & HYPOTHESIS LAB",
        "version": "1.0.0",
        "status": "available",
        "capabilities": [
            "deterministic_parameterized_models",
            "baseline_and_alternative_scenarios",
            "one_factor_at_a_time_sensitivity_analysis",
            "prediction_error_metrics",
            "reproducible_calculations",
        ],
        "provider_required": False,
        "persistence": False,
        "execution": {
            "arbitrary_code": False,
            "eval": False,
            "exec": False,
            "external_actions": False,
            "memory_write": False,
            "production_changes": False,
        },
        "limitations": [
            "Результат зависит от корректности заданной пользователем формулы и параметров.",
            "Анализ чувствительности меняет по одному параметру и не оценивает взаимодействия параметров.",
            "Метрики ошибки описывают только переданные фактические значения; это не гарантия точности будущего прогноза.",
            "Эксперименты не сохраняются между запросами.",
        ],
    }


@router.post("/simulate", dependencies=[Depends(auth)])
def simulate(body: SimulationIn):
    try:
        baseline = _evaluate_outputs(body.outputs, body.variables)
    except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
        return {
            "engine": "VERSAL SCIENTIFIC MODELING & HYPOTHESIS LAB",
            "status": "model_rejected",
            "error": str(exc)[:300],
            "provider_requests": 0,
            "code_execution": False,
        }

    scenarios = []
    for scenario in body.scenarios:
        values = dict(body.variables)
        values.update(scenario.overrides)
        try:
            predicted = _evaluate_outputs(body.outputs, values)
            scenarios.append({"name": scenario.name, "status": "calculated",
                              "overrides": scenario.overrides, "predictions": predicted})
        except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
            scenarios.append({"name": scenario.name, "status": "rejected",
                              "overrides": scenario.overrides, "error": str(exc)[:300]})

    return {
        "engine": "VERSAL SCIENTIFIC MODELING & HYPOTHESIS LAB",
        "version": "1.0.0",
        "status": "calculated",
        "baseline": {"parameters": body.variables, "predictions": baseline},
        "scenarios": scenarios,
        "sensitivity": _sensitivity(body.outputs, body.variables, baseline, body.sensitivity_pct),
        "fit_metrics": _error_metrics(baseline, body.actuals),
        "method": "deterministic_formula_evaluation_and_one_factor_at_a_time_sensitivity",
        "deterministic": True,
        "provider_requests": 0,
        "code_execution": False,
        "memory_write": False,
        "production_changed": False,
    }
