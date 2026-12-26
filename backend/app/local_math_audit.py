"""Free, deterministic arithmetic self-check for generated VERSAL answers.

Only standalone equation lines containing numeric arithmetic are inspected.
The checker never calls a model/provider, executes generated code, edits answers,
or claims to verify non-mathematical facts.
"""
from __future__ import annotations

import re
from typing import Any


from .reasoning_lab import evaluate_expression

router = APIRouter(prefix="/v1/reasoning/math-audit", tags=["local-math-audit"])

MAX_TEXT_CHARS = 12000
MAX_LINES = 30
MAX_EXPR_CHARS = 100
_ALLOWED = re.compile(r"^[0-9.()+*/%\-\s]+$")
_HAS_OPERATOR = re.compile(r"[+*/%()]|(?<!^)-")

