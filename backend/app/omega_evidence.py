"""Deterministic evidence ledger for VERSAL OMEGA.

This module grades the structure and provenance of supplied evidence. It does
not verify URLs, infer truth from prose, or treat a score as probability.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, Field, field_validator


SOURCE_WEIGHTS = {
    "primary": 1.0,
    "secondary": 0.7,
    "tertiary": 0.4,
    "user_input": 0.2,
    "unknown": 0.1,
}


class EvidenceItem(BaseModel):
    evidence_id: str = Field(min_length=1, max_length=80)
    source_ref: str = Field(min_length=1, max_length=500)
    source_type: Literal["primary", "secondary", "tertiary", "user_input", "unknown"] = "unknown"
    stance: Literal["supports", "contradicts"] 
    independently_verified: bool = False

    @field_validator("evidence_id", "source_ref")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Evidence identifiers and references cannot be blank.")
        return value


class EvidenceClaimIn(BaseModel):
    claim: str = Field(min_length=8, max_length=2000)
    evidence: list[EvidenceItem] = Field(default_factory=list, max_length=40)

    @field_validator("claim")
    @classmethod
    def claim_nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Claim cannot be blank.")
        return value


def evaluate_evidence_claim(body: EvidenceClaimIn) -> dict:
    """Return a provenance-aware evidence summary without asserting truth."""
    unique: dict[str, EvidenceItem] = {}
    duplicate_ids: list[str] = []
    for item in body.evidence:
        if item.evidence_id in unique:
            duplicate_ids.append(item.evidence_id)
            continue
        unique[item.evidence_id] = item

    support = [item for item in unique.values() if item.stance == "supports"]
    contradiction = [item for item in unique.values() if item.stance == "contradicts"]

    def strength(items: list[EvidenceItem]) -> float:
        # Repeated copies of one source do not increase evidence strength.
        by_source: dict[str, float] = {}
        for item in items:
            key = item.source_ref.casefold()
            weight = SOURCE_WEIGHTS[item.source_type]
            if item.independently_verified:
                weight *= 1.15
            by_source[key] = max(by_source.get(key, 0.0), min(weight, 1.0))
        return round(sum(by_source.values()), 3)

    support_strength = strength(support)
    contradiction_strength = strength(contradiction)
    support_sources = len({item.source_ref.casefold() for item in support})
    contradiction_sources = len({item.source_ref.casefold() for item in contradiction})
    verified_count = sum(1 for item in unique.values() if item.independently_verified)

    if not unique:
        status = "insufficient_evidence"
    elif support_strength > 0 and contradiction_strength > 0:
        status = "mixed_evidence"
    elif support_strength > 0:
        status = "evidence_supports_claim"
    else:
        status = "evidence_contradicts_claim"

    total = support_strength + contradiction_strength
    balance = (abs(support_strength - contradiction_strength) / total) if total else 0.0
    evidence_index = round(min(100.0, total / 3.0 * 100.0) * balance, 2)

    canonical = {
        "claim": body.claim,
        "evidence": [
            item.model_dump() for item in sorted(unique.values(), key=lambda x: x.evidence_id)
        ],
        "status": status,
        "support_strength": support_strength,
        "contradiction_strength": contradiction_strength,
    }
    fingerprint = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "engine": "VERSAL OMEGA EVIDENCE LEDGER",
        "status": status,
        "claim": body.claim,
        "evidence_count": len(unique),
        "duplicate_evidence_ids_ignored": sorted(set(duplicate_ids)),
        "supporting_sources": support_sources,
        "contradicting_sources": contradiction_sources,
        "independently_verified_items": verified_count,
        "support_strength": support_strength,
        "contradiction_strength": contradiction_strength,
        "evidence_index": evidence_index,
        "evidence_fingerprint": f"sha256:{fingerprint}",
        "interpretation": (
            "Структурный индекс полноты и баланса представленных свидетельств; не вероятность истинности."
        ),
        "next_step": (
            "Проверить первичные источники и разрешить противоречия."
            if status == "mixed_evidence" else
            "Получить независимые первичные источники."
            if status == "insufficient_evidence" else
            "Проверить актуальность, подлинность и независимость источников."
        ),
        "limitations": [
            "Модуль не открывает и не проверяет URL или документы.",
            "Тип источника и независимая проверка указываются вызывающей стороной и не подтверждаются автоматически.",
            "Несколько ссылок на один источник считаются одним источником.",
            "Индекс не является вероятностью, гарантией истины или оценкой общего интеллекта.",
        ],
        "provider_calls": 0,
        "external_network_calls": 0,
        "persistent_data_written": False,
    }
