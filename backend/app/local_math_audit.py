"""Free, deterministic arithmetic self-check for generated VERSAL answers.

Only standalone equation lines containing numeric arithmetic are inspected.
The checker never calls a model/provider, executes generated code, edits answers,
or claims to verify non-mathematical facts.
"""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .reasoning_lab import evaluate_expression
from .security import auth

router = APIRouter(prefix="/v1/reasoning/math-audit", tags=["local-math-audit"])

MAX_TEXT_CHARS = 12000
MAX_LINES = 30
MAX_EXPR_CHARS = 100
_ALLOWED = re.compile(r"^[0-9.()+*/%\-\s]+$")
_HAS_OPERATOR = re.compile(r"[+*/%()]|(?<!^)-")


class MathAuditIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)


def audit_arithmetic_text(text: str) -> dict[str, Any]:
    """Check simple numeric equalities written as standalone lines."""
    source = str(text or "")
    checks = []
    skipped = 0
    for raw_line in source.splitlines()[:MAX_LINES]:
        line = raw_line.strip().strip("`").strip()
        line = re.sub(r"^(?:[-*+]\\s+|\\d+[.)]\\s+)", "", line)
        if line.count("=") != 1:
            continue
        left, right = (part.strip() for part in line.split("=", 1))
        if not left or not right or len(left) > MAX_EXPR_CHARS or len(right) > MAX_EXPR_CHARS:
            continue
        if not (_ALLOWED.fullmatch(left) and _ALLOWED.fullmatch(right)):
            continue
        if not (_HAS_OPERATOR.search(left) or _HAS_OPERATOR.search(right)):
            continue
        try:
            lhs = evaluate_expression(left, {})
            rhs = evaluate_expression(right, {})
            if isinstance(lhs, bool) or isinstance(rhs, bool):
                continue
            difference = abs(float(lhs) - float(rhs))
            matches = difference <= max(1e-9, abs(float(lhs)) * 1e-9)
            checks.append({
                "equation": line[:220],
                "status": "matched" if matches else "mismatch",
                "left_value": lhs,
                "right_value": rhs,
                "absolute_difference": difference,
            })
        except (ValueError, ArithmeticError, OverflowError, TypeError):
            skipped += 1
    mismatches = [item for item in checks if item["status"] == "mismatch"]
    return {
        "engine": "VERSAL LOCAL MATHEMATICAL AUDITOR",
        "version": "1.0.0",
        "status": "issues_detected" if mismatches else "clear" if checks else "no_equations_found",
        "equations_checked": len(checks),
        "matched": sum(item["status"] == "matched" for item in checks),
        "mismatches": mismatches,
        "checks": checks,
        "unparsed_numeric_lines": skipped,
        "provider_requests": 0,
        "memory_write": False,
        "answer_modified": False,
        "limitations": [
            "Проверяются только отдельные строки с простыми числовыми равенствами.",
            "Текстовые доказательства, единицы измерения и факты не проверяются.",
            "Отсутствие найденных ошибок не доказывает правильность всего ответа.",
        ],
    }


@router.get("/status", dependencies=[Depends(auth)])
def math_audit_status():
    return {
        "engine": "VERSAL LOCAL MATHEMATICAL AUDITOR",
        "version": "1.0.0",
        "status": "available",
        "provider_required": False,
        "max_text_chars": MAX_TEXT_CHARS,
        "max_lines": MAX_LINES,
        "scope": "standalone_numeric_equalities",
    }


@router.post("/audit", dependencies=[Depends(auth)])
def math_audit(body: MathAuditIn):
    return audit_arithmetic_text(body.text)
