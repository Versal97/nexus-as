"""VERSAL Mathematical Reasoning Core.

A bounded, deterministic arithmetic and comparison evaluator. It never uses eval,
exec, provider calls, filesystem access, or generated code execution.
"""
import ast
import math
import operator
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StrictFloat, field_validator

from .security import auth

router = APIRouter(prefix="/v1/reasoning", tags=["mathematical-reasoning"])

MAX_NODES = 100
MAX_ABS_VALUE = 1e100
MAX_EXPONENT = 12
FUNCTIONS = {
    "abs": abs, "sqrt": math.sqrt, "log": math.log, "log10": math.log10,
    "exp": math.exp, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "floor": math.floor, "ceil": math.ceil, "round": round,
    "min": min, "max": max,
}
BINARY = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
COMPARE = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
}


class ExpressionIn(BaseModel):
    expression: str = Field(min_length=1, max_length=500)
    expected: StrictFloat | None = None
    tolerance: StrictFloat = Field(default=1e-9, ge=0, le=1e6)

    @field_validator("expected", "tolerance")
    @classmethod
    def validate_finite_comparison_values(cls, value):
        if value is not None and (not math.isfinite(value) or abs(value) > MAX_ABS_VALUE):
            raise ValueError("Ожидаемое значение и допуск должны быть конечными и ограниченными.")
        return value


class CalculateIn(BaseModel):
    variables: dict[str, StrictFloat] = Field(default_factory=dict, max_length=30)
    expressions: list[ExpressionIn] = Field(min_length=1, max_length=20)

    @field_validator("variables")
    @classmethod
    def validate_variables(cls, values):
        for name, value in values.items():
            if not name.isidentifier() or name.startswith("_"):
                raise ValueError("Имена переменных должны быть обычными идентификаторами.")
            if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
                raise ValueError("Значения переменных должны быть конечными и ограниченными.")
        return values


def _finite(value: Any):
    if isinstance(value, bool):
        return value
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Результат не является конечным числом.")
    if abs(value) > MAX_ABS_VALUE:
        raise ValueError("Результат превышает допустимый диапазон.")
    return value


def _number(value: Any):
    """Require a finite numeric value; Python booleans are not numbers here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Логическое значение нельзя использовать как число.")
    return _finite(value)


def evaluate_expression(expression: str, variables: dict[str, float]):
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise ValueError("Некорректное математическое выражение.") from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ValueError("Выражение слишком сложное.")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return _number(node.value)
        if isinstance(node, ast.Name):
            if node.id == "pi":
                return math.pi
            if node.id == "e":
                return math.e
            if node.id not in variables:
                raise ValueError("Неизвестная переменная: " + node.id)
            return _number(variables[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            left, right = _number(visit(node.left)), _number(visit(node.right))
            if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
                raise ValueError("Степень превышает допустимый предел.")
            return _finite(BINARY[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
            operand = visit(node.operand)
            if isinstance(node.op, ast.Not):
                if not isinstance(operand, bool):
                    raise ValueError("Логическое отрицание требует логического выражения.")
                return not operand
            return _finite(UNARY[type(node.op)](_number(operand)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = FUNCTIONS.get(node.func.id)
            if function is None or node.keywords or len(node.args) > 10:
                raise ValueError("Функция не разрешена или имеет слишком много аргументов.")
            args = [_number(visit(arg)) for arg in node.args]
            return _finite(function(*args))
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
            operation = COMPARE.get(type(node.ops[0]))
            if operation is None:
                raise ValueError("Тип сравнения не поддерживается.")
            return operation(
                _number(visit(node.left)),
                _number(visit(node.comparators[0])),
            )
        if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            is_and = isinstance(node.op, ast.And)
            for item in node.values:
                value = visit(item)
                if not isinstance(value, bool):
                    raise ValueError("Логическая операция требует логических выражений.")
                if is_and and not value:
                    return False
                if not is_and and value:
                    return True
            return is_and
        raise ValueError("Выражение содержит неподдерживаемую или небезопасную конструкцию.")

    try:
        return visit(tree)
    except (ArithmeticError, OverflowError, TypeError) as exc:
        raise ValueError("Математическая операция не может быть выполнена.") from exc


@router.get("/status", dependencies=[Depends(auth)])
def reasoning_status():
    return {
        "engine": "VERSAL MATHEMATICAL REASONING CORE",
        "version": "1.0.0",
        "status": "available",
        "capabilities": ["bounded_arithmetic", "numeric_functions", "variable_substitution",
                         "logical_comparisons", "expected_value_checks"],
        "provider_required": False,
        "execution": {"eval": False, "exec": False, "external_actions": False,
                      "memory_write": False, "production_changes": False},
        "limitations": ["Это вычислительный модуль, а не доказатель общего математического утверждения.",
                        "Поддерживается ограниченный набор арифметических и логических выражений."],
    }


@router.post("/calculate", dependencies=[Depends(auth)])
def calculate(body: CalculateIn):
    results = []
    for item in body.expressions:
        try:
            value = evaluate_expression(item.expression, body.variables)
            matches = None
            if item.expected is not None:
                if isinstance(value, bool):
                    raise ValueError("Ожидаемое числовое значение нельзя сравнивать с логическим результатом.")
                matches = abs(value - item.expected) <= item.tolerance
            results.append({"expression": item.expression, "status": "calculated",
                            "value": value, "expected": item.expected,
                            "tolerance": item.tolerance, "expected_match": matches})
        except (ValueError, ArithmeticError, OverflowError, TypeError) as exc:
            results.append({"expression": item.expression, "status": "rejected",
                            "error": str(exc)[:300], "expected": item.expected,
                            "expected_match": False if item.expected is not None else None})
    return {"engine": "VERSAL MATHEMATICAL REASONING CORE", "count": len(results),
            "results": results, "deterministic": True,
            "provider_requests": 0, "code_execution": False}
