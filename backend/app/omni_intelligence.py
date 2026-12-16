"""VERSAL Omni-Intelligence: bounded orchestration of configured model providers.

Provider agreement is treated as a comparison signal, never as proof of truth.
The endpoint is read-only: it does not write memory, execute code, or change
production. Each request can incur provider charges for configured services.
"""
import concurrent.futures
import re
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .model_hub import PROVIDERS, call_provider, configured_providers
from .security import auth

router = APIRouter(prefix="/v1/omni-intelligence", tags=["VERSAL Omni-Intelligence"])


class OmniRunIn(BaseModel):
    task: str = Field(min_length=3, max_length=12000)
    providers: list[Literal["openai", "claude", "gemini"]] = Field(
        default_factory=lambda: list(PROVIDERS), min_length=1, max_length=3
    )
    stakes: Literal["low", "normal", "high", "critical"] = "normal"


def _tokens(value: str) -> set[str]:
    return {
        token.casefold()
        for token in re.findall(r"[\w-]{3,}", value or "")
        if token.casefold() not in {"это", "как", "что", "для", "при", "или", "the", "and", "for", "with"}
    }


def observe_outputs(results: list[dict], stakes: str) -> dict:
    """Run a deterministic metacognitive audit of response quality signals.

    This observer measures presentation and process signals only. It cannot
    verify factual correctness, source authenticity, or model independence.
    """
    completed = [
        item for item in results
        if item.get("status") == "completed" and str(item.get("answer") or "").strip()
    ]
    failed = [
        item for item in results
        if item.get("status") in {"failed", "error"}
    ]
    not_configured = [
        item for item in results if item.get("status") == "not_configured"
    ]
    uncertainty_markers = (
        "не уверен", "неизвестно", "возможно", "вероятно", "предполож",
        "не могу подтвердить", "i'm not sure", "uncertain", "possibly",
        "likely", "cannot verify",
    )
    source_markers = (
        "http://", "https://", "источник", "по данным", "согласно",
        "according to", "source:",
    )
    audits = []
    flags = []
    for item in completed:
        answer = str(item.get("answer") or "").strip()
        folded = answer.casefold()
        words = re.findall(r"[\w-]+", answer)
        has_uncertainty = any(marker in folded for marker in uncertainty_markers)
        mentions_sources = any(marker in folded for marker in source_markers)
        word_count = len(words)
        if word_count < 20:
            length_signal = "very_short"
        elif word_count < 60:
            length_signal = "short"
        else:
            length_signal = "substantive_length"
        audits.append({
            "provider": item.get("provider", "unknown"),
            "word_count": word_count,
            "length_signal": length_signal,
            "uncertainty_language_detected": has_uncertainty,
            "source_language_detected": mentions_sources,
            "source_verification": "not_performed",
        })
        if length_signal == "very_short":
            flags.append("very_short_answer:" + str(item.get("provider", "unknown")))
        if not mentions_sources:
            flags.append("no_source_language:" + str(item.get("provider", "unknown")))
        if not has_uncertainty:
            flags.append("no_explicit_uncertainty_marker:" + str(item.get("provider", "unknown")))

    if not completed:
        flags.append("no_completed_answers")
    if len(completed) == 1:
        flags.append("single_provider_only")
    if failed:
        flags.append("provider_failures")
    if not_configured:
        flags.append("providers_not_configured")
    if stakes in {"high", "critical"}:
        flags.append("human_review_required_by_risk_level")

    if stakes == "critical":
        priority = "critical"
    elif stakes == "high" or failed or not completed:
        priority = "high"
    elif len(completed) < 2 or any("very_short_answer" in flag for flag in flags):
        priority = "medium"
    else:
        priority = "normal"

    return {
        "observer": "VERSAL META-OBSERVER",
        "version": "1.0.0",
        "mode": "deterministic_heuristics",
        "review_priority": priority,
        "signals": audits,
        "flags": flags,
        "assessment": (
            "Оценены только структура, длина и языковые маркеры ответов. "
            "Истинность утверждений и подлинность источников не проверялись."
        ),
        "recommended_next_step": (
            "Проверь ключевые утверждения по независимым первичным источникам; "
            "при высоком или критическом риске требуется проверка человеком."
        ),
        "limitations": [
            "Наличие слов об источниках не означает, что источник существует или подтверждает тезис.",
            "Отсутствие маркера неопределённости не означает высокой уверенности.",
            "Эвристики не являются независимой моделью и не подтверждают факты.",
        ],
    }


def compare_outputs(results: list[dict], stakes: str) -> dict:
    """Compare provider outputs transparently; never infer factual correctness."""
    completed = [item for item in results if item.get("status") == "completed" and item.get("answer")]
    if not completed:
        return {
            "decision": "no_provider_available",
            "agreement_signal": None,
            "shared_terms": [],
            "disagreement_signal": "not_assessed",
            "reason": "Нет завершённых ответов провайдеров.",
        }

    token_sets = [_tokens(item["answer"]) for item in completed]
    shared = set.intersection(*token_sets) if token_sets else set()
    union = set.union(*token_sets) if token_sets else set()
    agreement = round(len(shared) / len(union), 3) if union else 0.0
    pairwise = []
    for index, left in enumerate(completed):
        for right in completed[index + 1:]:
            a, b = _tokens(left["answer"]), _tokens(right["answer"])
            denom = len(a | b)
            pairwise.append({
                "providers": [left["provider"], right["provider"]],
                "lexical_similarity": round(len(a & b) / denom, 3) if denom else 0.0,
            })

    if stakes in {"high", "critical"}:
        decision = "human_review"
    elif len(completed) < 2:
        decision = "single_provider_only"
    else:
        decision = "needs_external_verification"

    return {
        "decision": decision,
        "completed_provider_count": len(completed),
        "agreement_signal": agreement,
        "shared_terms": sorted(shared)[:30],
        "pairwise_similarity": pairwise,
        "disagreement_signal": "compare_pairwise_similarity_and_full_answers",
        "reason": (
            "Совпадение формулировок не подтверждает истинность. "
            "Проверь ключевые утверждения по независимым первичным источникам."
        ),
    }


@router.get("/status", dependencies=[Depends(auth)])
def omni_status():
    providers = configured_providers()
    return {
        "engine": "VERSAL OMNI-INTELLIGENCE",
        "version": "1.0.0",
        "available": any(item["configured"] for item in providers),
        "providers": providers,
        "workflow": ["parallel_provider_answers", "cross_model_comparison", "meta_observer", "risk_gate"],
        "meta_observer": {"available": True, "mode": "deterministic_heuristics", "fact_checking": False},
        "limitations": [
            "Сходство ответов — лексический сигнал, а не фактологическая проверка.",
            "Провайдеры могут использовать разные версии моделей и иметь разные ограничения.",
            "Внешние источники автоматически не проверяются.",
        ],
        "safety": {
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        },
    }


@router.post("/run", dependencies=[Depends(auth)])
def run_omni_intelligence(body: OmniRunIn):
    selected = list(dict.fromkeys(body.providers))
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, len(selected))) as pool:
        futures = {name: pool.submit(call_provider, name, body.task) for name in selected}
        results = []
        for name in selected:
            try:
                results.append(futures[name].result())
            except Exception as exc:
                # A provider-specific failure must not discard successful peer results.
                results.append({
                    "provider": name,
                    "status": "failed",
                    "error": type(exc).__name__,
                    "answer": "",
                })

    comparison = compare_outputs(results, body.stakes)
    meta_observer = observe_outputs(results, body.stakes)
    completed = [item["provider"] for item in results if item.get("status") == "completed"]
    if not completed and all(item.get("status") == "not_configured" for item in results):
        status = "not_configured"
    elif completed:
        status = "completed"
    else:
        status = "provider_errors"

    return {
        "engine": "VERSAL OMNI-INTELLIGENCE",
        "version": "1.0.0",
        "status": status,
        "task": body.task,
        "results": results,
        "comparison": comparison,
        "meta_observer": meta_observer,
        "execution": {
            "requested_providers": selected,
            "completed_providers": completed,
            "provider_requests": len(selected),
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
            "human_approval_required_for_changes": True,
        },
        "cost_notice": "Каждый настроенный провайдер может тарифицировать отдельный запрос.",
    }
