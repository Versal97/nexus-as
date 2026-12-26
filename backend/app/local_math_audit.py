"""Free, deterministic arithmetic self-check for generated VERSAL answers.

Only standalone equation lines containing numeric arithmetic are inspected.
The checker never calls a model/provider, executes generated code, edits answers,
or claims to verify non-mathematical facts.
"""
from __future__ import annotations

import re
from typing import Any

from .reasoning_lab import evaluate_expression

MAX_TEXT_CHARS = 12000
MAX_LINES = 30
MAX_EXPR_CHARS = 100
_ALLOWED = re.compile(r"^[0-9.()+*/%\\-\\s]+$")
_HAS_OPERATOR = re.compile(r"[+*/%()]|(?<!^)-")


def audit_arithmetic_text(text: str) -> dict[str, Any]:
    """Check bounded, standalone numeric equalities without retaining input."""
    source = str(text or "")
    input_truncated = len(source) > MAX_TEXT_CHARS
    bounded_source = source[:MAX_TEXT_CHARS]
    lines = bounded_source.splitlines()
    lines_truncated = len(lines) > MAX_LINES
    checks = []
    skipped = 0

    for raw_line in lines[:MAX_LINES]:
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
            left_value, right_value = float(lhs), float(rhs)
            difference = abs(left_value - right_value)
            scale = max(abs(left_value), abs(right_value))
            matches = difference <= max(1e-9, scale * 1e-9)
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
        "version": "1.1.0",
        "status": "issues_detected" if mismatches else "clear" if checks else "no_equations_found",
        "equations_checked": len(checks),
        "matched": sum(item["status"] == "matched" for item in checks),
        "mismatches": mismatches,
        "checks": checks,
        "unparsed_numeric_lines": skipped,
        "input_truncated": input_truncated,
        "lines_examined": min(len(lines), MAX_LINES),
        "lines_truncated": lines_truncated,
        "provider_requests": 0,
        "memory_write": False,
        "answer_modified": False,
        "limitations": [
            "Проверяются только отдельные строки с простыми числовыми равенствами.",
            "Текстовые доказательства, единицы измерения и факты не проверяются.",
            "Отсутствие найденных ошибок не доказывает правильность всего ответа.",
            "Проверка ограничена 12 000 символами, 30 строками и выражениями до 100 символов.",
        ],
    }
