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
        "workflow": ["parallel_provider_answers", "cross_model_comparison", "risk_gate"],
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
