"""Reusable VERSAL Meta-Observer for chat and standalone audits.

The observer evaluates deterministic presentation/process signals only. It does
not verify factual correctness, browse sources, retain a separate answer copy,
or change state.
"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .omni_intelligence import observe_outputs
from .versal_ai6 import build_ai6_quality_summary
from .security import auth
from .local_math_audit import audit_arithmetic_text

MAX_CHAT_AUDIT_CHARS = 12000
META_OBSERVER_VERSION = "1.3.0"


def _aggregate_math_audits(answer_audits: list[dict]) -> dict:
    """Aggregate bounded per-answer arithmetic checks without retaining answers."""
    checks = []
    mismatches = []
    for item in answer_audits:
        provider = str(item.get("provider", "unknown"))[:80]
        audit = item.get("audit", {})
        if not isinstance(audit, dict):
            continue
        for check in audit.get("checks", []):
            if isinstance(check, dict):
                checks.append(check)
        for mismatch in audit.get("mismatches", []):
            if isinstance(mismatch, dict):
                mismatches.append({"provider": provider, **mismatch})
    equations_checked = len(checks)
    return {
        "engine": "VERSAL LOCAL MATHEMATICAL AUDITOR",
        "version": "1.0.0",
        "status": (
            "issues_detected" if mismatches
            else "clear" if equations_checked
            else "no_equations_found"
        ),
        "answers_audited": len(answer_audits),
        "equations_checked": equations_checked,
        "matched": sum(item.get("status") == "matched" for item in checks),
        "mismatches": mismatches,
        "provider_requests": 0,
        "memory_write": False,
        "answer_modified": False,
    }


def audit_chat_answer(task: str, answer: str, stakes: str = "normal") -> dict:
    """Audit a completed chat answer without another model/provider call."""
    text = str(answer or "")
    report = observe_outputs([{
        "provider": "versal-core",
        "status": "completed" if text.strip() else "failed",
        "answer": text[:MAX_CHAT_AUDIT_CHARS],
    }], stakes)
    report["input_truncated"] = len(text) > MAX_CHAT_AUDIT_CHARS
    report["math_audit"] = audit_arithmetic_text(text[:MAX_CHAT_AUDIT_CHARS])
    report["chat_integration"] = True
    report["review_stakes"] = stakes
    return report


def build_chat_quality_review(report: dict) -> dict:
    """Adapt the local post-generation observer into the shared AI6 quality schema.

    No model/provider call is made here. Medium-priority presentation signals
    remain informational; high/critical risk and arithmetic mismatches require review.
    """
    check = {
        "adapter_id": "chat_post_generation_meta_observer",
        "module": "omni_intelligence.observe_outputs",
        "status": "completed",
        "result": report if isinstance(report, dict) else {},
    }
    quality = build_ai6_quality_summary(
        [check],
        str(report.get("review_stakes", "normal")) if isinstance(report, dict) else "normal",
    )
    math_audit = report.get("math_audit", {}) if isinstance(report, dict) else {}
    mismatches = math_audit.get("mismatches", []) if isinstance(math_audit, dict) else []
    if mismatches:
        warning_codes = set(quality.get("warning_codes", []))
        warning_codes.add("local_arithmetic_mismatch")
        quality["warning_codes"] = sorted(warning_codes)
        quality.setdefault("findings", []).append({
            "code": "local_arithmetic_mismatch",
            "mismatch_count": len(mismatches),
            "provider_review_required": True,
        })
        quality["quality_status"] = "review_required"
        quality["human_review_required"] = True
        synthesis = quality.setdefault("synthesis", {})
        recommendations = synthesis.setdefault("recommendations", [])
        recommendations.insert(
            0,
            "Проверить обнаруженные арифметические расхождения до использования ответа.",
        )
    quality["mode"] = "post_generation_chat_review"
    quality["factual_verification"] = {
        "performed": False,
        "external_sources_checked": False,
        "claims_independently_verified": False,
    }
    quality["execution"] = {
        "provider_calls": 0,
        "memory_write": False,
        "code_execution": False,
        "external_actions": False,
        "production_changes": False,
    }
    return quality


def meta_observer_chat_note(report: dict) -> str:
    """Return a note for arithmetic mismatches and/or elevated risk."""
    notes = []
    math_audit = report.get("math_audit", {})
    mismatches = math_audit.get("mismatches", []) if isinstance(math_audit, dict) else []
    if mismatches:
        equations = "; ".join(
            str(item.get("equation", ""))[:220]
            for item in mismatches[:3]
            if isinstance(item, dict)
        )
        notes.append(
            "Локальная математическая проверка VERSAL обнаружила возможное "
            "расхождение: " + equations
            + ". Проверьте вычисление; остальные факты и доказательства не проверялись."
        )
    priority = report.get("review_priority", "normal")
    if priority in {"high", "critical"}:
        level = "критический" if priority == "critical" else "высокий"
        notes.append(
            f"Meta-Observer VERSAL: {level} уровень риска — требуется проверка человеком. "
            "Модуль оценил только структуру и языковые сигналы; фактическая точность и источники не проверялись."
        )
    if report.get("input_truncated"):
        notes.append("Для аудита использована только часть ответа.")
    return " ".join(notes)


router = APIRouter(prefix="/v1/meta-observer", tags=["VERSAL Meta-Observer"])


class MetaObserverAnswer(BaseModel):
    provider: str = Field(default="versal-core", min_length=1, max_length=80)
    answer: str = Field(min_length=1, max_length=12000)


class MetaObserverAuditIn(BaseModel):
    task: str = Field(min_length=3, max_length=4000)
    answers: list[MetaObserverAnswer] = Field(min_length=1, max_length=3)
    stakes: Literal["low", "normal", "high", "critical"] = "normal"


@router.get("/status", dependencies=[Depends(auth)])
def meta_observer_status():
    return {
        "engine": "VERSAL META-OBSERVER",
        "version": META_OBSERVER_VERSION,
        "available": True,
        "chat_integration": True,
        "integration_scope": "main_chat_and_standalone_audit",
        "mode": "deterministic_heuristics",
        "checks": [
            "answer_length_signal",
            "standalone_numeric_equality_check",
            "explicit_uncertainty_language",
            "source_language_presence",
            "provider_failure_and_missing_answer",
            "risk_based_human_review",
        ],
        "fact_checking": False,
        "source_verification": False,
        "answer_retention": False,
        "code_execution": False,
        "production_changes": False,
    }


@router.post("/audit", dependencies=[Depends(auth)])
def audit_answers(body: MetaObserverAuditIn):
    """Audit supplied answer text without making provider calls or storing content."""
    results = [
        {"provider": item.provider, "status": "completed", "answer": item.answer}
        for item in body.answers
    ]
    report = observe_outputs(results, body.stakes)
    answer_math_audits = [
        {
            "provider": item.provider,
            "audit": audit_arithmetic_text(item.answer[:MAX_CHAT_AUDIT_CHARS]),
        }
        for item in body.answers
    ]
    report["math_audit"] = _aggregate_math_audits(answer_math_audits)
    quality_report = dict(report)
    quality_report["review_stakes"] = body.stakes
    quality_review = build_chat_quality_review(quality_report)
    return {
        "engine": "VERSAL META-OBSERVER",
        "version": META_OBSERVER_VERSION,
        "task": body.task,
        "audit": report,
        "math_audits": answer_math_audits,
        "quality_review": quality_review,
        "execution": {
            "provider_calls": 0,
            "answer_retention": False,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
        "notice": (
            "Это эвристический аудит структуры и языковых сигналов и ограниченная "
            "локальная проверка отдельных числовых равенств. Он не подтверждает "
            "истинность ответа и не проверяет источники."
        ),
    }
