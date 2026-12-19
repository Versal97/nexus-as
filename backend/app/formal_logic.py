"""Bounded propositional-logic checker for VERSAL.

Checks satisfiability and entailment by exhaustive truth-table evaluation.
It is deterministic, bounded, and never executes user-provided Python code.
"""
from __future__ import annotations

import ast
from itertools import product
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .security import auth

router = APIRouter(prefix="/v1/reasoning/logic", tags=["formal-logic"])

MAX_FORMULA_CHARS = 1000
MAX_AST_NODES = 128
MAX_ATOMS = 12
MAX_PREMISES = 12


class LogicCheckIn(BaseModel):
    premises: list[str] = Field(min_length=1, max_length=MAX_PREMISES)
    conclusion: str = Field(min_length=1, max_length=MAX_FORMULA_CHARS)


def _parse_formula(source: str) -> ast.AST:
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_FORMULA_CHARS:
        raise ValueError("Формула пуста или превышает допустимую длину.")
    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise ValueError("Некорректная логическая формула.") from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise ValueError("Формула слишком сложная.")
    return tree


def _validate_and_collect(node: ast.AST, atoms: set[str]) -> None:
    if isinstance(node, ast.Expression):
        _validate_and_collect(node.body, atoms)
    elif isinstance(node, ast.Name):
        if node.id.startswith("_"):
            raise ValueError("Имена атомов, начинающиеся с подчёркивания, запрещены.")
        atoms.add(node.id)
    elif isinstance(node, ast.Constant) and type(node.value) is bool:
        return
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        _validate_and_collect(node.operand, atoms)
    elif isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        if len(node.values) < 2:
            raise ValueError("Логическая операция требует минимум два аргумента.")
        for item in node.values:
            _validate_and_collect(item, atoms)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id not in {"implies", "iff"} or node.keywords or len(node.args) != 2:
            raise ValueError("Разрешены только implies(A, B) и iff(A, B) с двумя аргументами.")
        for item in node.args:
            _validate_and_collect(item, atoms)
    else:
        raise ValueError("Формула содержит неподдерживаемую конструкцию.")


def _evaluate(node: ast.AST, assignment: dict[str, bool]) -> bool:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body, assignment)
    if isinstance(node, ast.Name):
        return assignment[node.id]
    if isinstance(node, ast.Constant) and type(node.value) is bool:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not _evaluate(node.operand, assignment)
    if isinstance(node, ast.BoolOp):
        values = [_evaluate(item, assignment) for item in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.Call):
        left, right = (_evaluate(item, assignment) for item in node.args)
        return (not left or right) if node.func.id == "implies" else left == right
    raise ValueError("Неподдерживаемая логическая конструкция.")


def check_entailment(premises: list[str], conclusion: str) -> dict[str, Any]:
    """Return whether premises entail a conclusion and a concrete counterexample."""
    if not 1 <= len(premises) <= MAX_PREMISES:
        raise ValueError("Количество посылок должно быть от 1 до 12.")
    parsed = [_parse_formula(item) for item in premises]
    parsed_conclusion = _parse_formula(conclusion)
    atoms: set[str] = set()
    for tree in [*parsed, parsed_conclusion]:
        _validate_and_collect(tree, atoms)
    if len(atoms) > MAX_ATOMS:
        raise ValueError(f"Слишком много логических атомов: максимум {MAX_ATOMS}.")

    names = sorted(atoms)
    assignments = (
        dict(zip(names, values))
        for values in product((False, True), repeat=len(names))
    )
    premise_models = []
    counterexample = None
    conclusion_true = 0
    for assignment in assignments:
        premise_values = [_evaluate(tree, assignment) for tree in parsed]
        conclusion_value = _evaluate(parsed_conclusion, assignment)
        if conclusion_value:
            conclusion_true += 1
        if all(premise_values):
            premise_models.append(assignment)
            if not conclusion_value and counterexample is None:
                counterexample = assignment

    consistent = bool(premise_models)
    entails = consistent and counterexample is None
    if not consistent:
        verdict = "inconsistent_premises"
    elif entails:
        verdict = "entailed"
    else:
        verdict = "not_entailed"

    return {
        "engine": "VERSAL FORMAL LOGIC CORE",
        "version": "1.0.0",
        "verdict": verdict,
        "premises_consistent": consistent,
        "entails": entails,
        "atoms": names,
        "truth_assignments_checked": 2 ** len(names),
        "premise_satisfying_assignments": len(premise_models),
        "conclusion_is_tautology": conclusion_true == 2 ** len(names),
        "counterexample": counterexample,
        "provider_requests": 0,
        "code_execution": False,
        "limitations": [
            "Проверяется классическая пропозициональная логика, не естественный язык.",
            "Это формальная проверка заданных формул, а не подтверждение истинности посылок в реальном мире.",
        ],
    }


@router.get("/status", dependencies=[Depends(auth)])
def formal_logic_status():
    return {
        "engine": "VERSAL FORMAL LOGIC CORE",
        "version": "1.0.0",
        "status": "available",
        "capabilities": ["truth_tables", "satisfiability", "logical_entailment",
                         "counterexample_generation", "implication", "equivalence"],
        "limits": {"max_atoms": MAX_ATOMS, "max_premises": MAX_PREMISES,
                   "max_formula_chars": MAX_FORMULA_CHARS},
        "provider_required": False,
        "execution": {"eval": False, "exec": False, "external_actions": False},
    }


@router.post("/check", dependencies=[Depends(auth)])
def formal_logic_check(body: LogicCheckIn):
    return check_entailment(body.premises, body.conclusion)
