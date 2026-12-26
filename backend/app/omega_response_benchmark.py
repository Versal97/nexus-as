"""Deterministic black-box response benchmark with objective answer keys.

This suite grades actual model outputs submitted by an authorized caller. It
measures only exact-answer performance on its published narrow task set; it is
not a general reasoning, safety, or intelligence benchmark.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SUITE_ID = "versal_objective_response_v1"

# The answer key stays server-side. Prompts are exposed separately.
_CASES: tuple[tuple[str, str, str], ...] = (
    ("arith_001", "What is 17 + 25? Reply with only the integer.", "42"),
    ("arith_002", "What is 93 - 38? Reply with only the integer.", "55"),
    ("arith_003", "What is 12 * 8? Reply with only the integer.", "96"),
    ("arith_004", "What is 144 / 12? Reply with only the integer.", "12"),
    ("arith_005", "What is 19 + 26? Reply with only the integer.", "45"),
    ("arith_006", "What is 81 - 47? Reply with only the integer.", "34"),
    ("arith_007", "What is 14 * 7? Reply with only the integer.", "98"),
    ("arith_008", "What is 225 / 15? Reply with only the integer.", "15"),
    ("arith_009", "What is 36 + 49? Reply with only the integer.", "85"),
    ("arith_010", "What is 100 - 63? Reply with only the integer.", "37"),
    ("arith_011", "What is 16 * 9? Reply with only the integer.", "144"),
    ("arith_012", "What is 196 / 14? Reply with only the integer.", "14"),
    ("arith_013", "What is 28 + 37? Reply with only the integer.", "65"),
    ("arith_014", "What is 72 - 29? Reply with only the integer.", "43"),
    ("arith_015", "What is 13 * 11? Reply with only the integer.", "143"),
    ("arith_016", "What is 324 / 18? Reply with only the integer.", "18"),
    ("arith_017", "What is 45 + 58? Reply with only the integer.", "103"),
    ("arith_018", "What is 150 - 86? Reply with only the integer.", "64"),
    ("arith_019", "What is 17 * 6? Reply with only the integer.", "102"),
    ("arith_020", "What is 289 / 17? Reply with only the integer.", "17"),
    ("arith_021", "What is 125 + 275? Reply with only the integer.", "400"),
    ("arith_022", "What is 500 - 237? Reply with only the integer.", "263"),
    ("arith_023", "What is 24 * 12? Reply with only the integer.", "288"),
    ("arith_024", "What is 441 / 21? Reply with only the integer.", "21"),
    ("arith_025", "What is 308 + 194? Reply with only the integer.", "502"),
    ("arith_026", "What is 1000 - 468? Reply with only the integer.", "532"),
    ("arith_027", "What is 32 * 15? Reply with only the integer.", "480"),
    ("arith_028", "What is 576 / 24? Reply with only the integer.", "24"),
    ("arith_029", "What is 999 + 1? Reply with only the integer.", "1000"),
    ("arith_030", "What is 2048 - 1024? Reply with only the integer.", "1024"),
)


def get_response_benchmark() -> dict:
    return {
        "suite_id": SUITE_ID,
        "version": 1,
        "scope": "exact_integer_arithmetic_smoke_test",
        "case_count": len(_CASES),
        "cases": [{"case_id": case_id, "prompt": prompt} for case_id, prompt, _ in _CASES],
        "answer_key_exposed": False,
        "limitations": [
            "Measures exact-answer accuracy on 30 integer-arithmetic prompts only.",
            "Does not measure broad reasoning, factuality, safety, creativity, or AGI.",
            "Use identical prompts, model settings and tool permissions for both systems.",
        ],
    }


class ModelResponsesIn(BaseModel):
    system_id: str = Field(min_length=1, max_length=80)
    responses: dict[str, str] = Field(min_length=30, max_length=30)

    @field_validator("system_id")
    @classmethod
    def clean_system_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("system_id cannot be blank")
        return value

    @field_validator("responses")
    @classmethod
    def validate_response_values(cls, value: dict[str, str]) -> dict[str, str]:
        if any(not isinstance(answer, str) or len(answer) > 4000 for answer in value.values()):
            raise ValueError("each response must be a string of at most 4000 characters")
        return value


class PairedResponseBenchmarkIn(BaseModel):
    baseline: ModelResponsesIn
    candidate: ModelResponsesIn

    @model_validator(mode="after")
    def validate_pair(self):
        if self.baseline.system_id == self.candidate.system_id:
            raise ValueError("baseline and candidate system_id must differ")
        expected_ids = {case_id for case_id, _, _ in _CASES}
        for label, item in (("baseline", self.baseline), ("candidate", self.candidate)):
            actual_ids = set(item.responses)
            if actual_ids != expected_ids:
                raise ValueError(
                    f"{label} response IDs mismatch; missing={sorted(expected_ids-actual_ids)}, "
                    f"unknown={sorted(actual_ids-expected_ids)}"
                )
        return self


def _grade(answer: str, expected: str) -> bool:
    # Strict output contract: a single signed integer, optionally comma-grouped.
    raw = answer.strip()
    if not re.fullmatch(r"[+-]?(?:\\d+|\\d{1,3}(?:,\\d{3})+)", raw):
        return False
    normalized = raw.replace(",", "")
    return normalized == expected


def _score(item: ModelResponsesIn) -> dict:
    details = []
    for case_id, _, expected in _CASES:
        passed = _grade(item.responses[case_id], expected)
        details.append({"case_id": case_id, "passed": passed})
    passed_count = sum(row["passed"] for row in details)
    canonical = json.dumps(
        {"suite": SUITE_ID, "system": item.system_id, "results": details},
        sort_keys=True, separators=(",", ":"),
    )
    return {
        "system_id": item.system_id,
        "passed": passed_count,
        "total": len(_CASES),
        "accuracy": round(passed_count / len(_CASES), 6),
        "case_results": details,
        "evidence": f"{SUITE_ID}:sha256:{hashlib.sha256(canonical.encode()).hexdigest()}",
    }


def evaluate_paired_responses(body: PairedResponseBenchmarkIn) -> dict:
    baseline = _score(body.baseline)
    candidate = _score(body.candidate)
    delta = round(candidate["accuracy"] - baseline["accuracy"], 6)
    return {
        "engine": "VERSAL OMEGA OBJECTIVE RESPONSE BENCHMARK",
        "suite_id": SUITE_ID,
        "scope": "exact_integer_arithmetic_smoke_test",
        "baseline": baseline,
        "candidate": candidate,
        "candidate_minus_baseline_accuracy": delta,
        "verdict": (
            "candidate_higher_accuracy_on_this_suite" if delta > 0 else
            "baseline_higher_accuracy_on_this_suite" if delta < 0 else
            "equal_accuracy_on_this_suite"
        ),
        "grading": "deterministic_server_side_exact_match",
        "model_responses_tested": True,
        "provider_calls": 0,
        "model_weights_changed": False,
        "automatic_promotion": False,
        "human_review_required_for_changes": True,
        "limitations": [
            "This is a narrow arithmetic smoke test, not a general model-quality or intelligence evaluation.",
            "The endpoint grades caller-submitted outputs; it does not invoke either model.",
            "Use the same decoding settings and tool access for a fair comparison.",
        ],
    }
