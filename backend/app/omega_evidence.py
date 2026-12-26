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
    """Summarize evidence while neutralizing duplicate-ID and same-source conflicts."""
    grouped: dict[str, list[EvidenceItem]] = {}
    for item in body.evidence:
        grouped.setdefault(item.evidence_id, []).append(item)

    duplicate_ids = sorted(key for key, items in grouped.items() if len(items) > 1)
    conflicting_ids = sorted(
        key for key, items in grouped.items()
        if len({json.dumps(item.model_dump(), sort_keys=True) for item in items}) > 1
    )
    # Identical repeated records count once. Reused IDs with different contents
    # are excluded entirely rather than silently trusting whichever arrived first.
    unique = {
        key: items[0] for key, items in grouped.items()
        if key not in conflicting_ids
    }

    by_source: dict[str, list[EvidenceItem]] = {}
    for item in unique.values():
        by_source.setdefault(item.source_ref.casefold(), []).append(item)
    conflicted_sources = sorted(
        source for source, items in by_source.items()
        if len({item.stance for item in items}) > 1
    )
    eligible = {
        source: items for source, items in by_source.items()
        if source not in conflicted_sources
    }

    def strength(stance: str) -> float:
        values = []
        for items in eligible.values():
            if items[0].stance != stance:
                continue
            # A source contributes once; retain its strongest supplied provenance
            # descriptor without making the result depend on input ordering.
            source_weights = [
                SOURCE_WEIGHTS[item.source_type] * (1.15 if item.independently_verified else 1.0)
                for item in items
            ]
            values.append(min(max(source_weights), 1.0))
        return round(sum(values), 3)

    support_strength = strength("supports")
    contradiction_strength = strength("contradicts")
    support_sources = sum(1 for items in eligible.values() if items[0].stance == "supports")
    contradiction_sources = sum(1 for items in eligible.values() if items[0].stance == "contradicts")
    verified_count = sum(1 for item in unique.values() if item.independently_verified)

    if not unique and not (conflicting_ids or conflicted_sources):
        status = "insufficient_evidence"
    elif conflicting_ids or conflicted_sources:
        status = "conflicted_evidence" if not (support_strength or contradiction_strength) else "mixed_evidence"
    elif support_strength > 0 and contradiction_strength > 0:
        status = "mixed_evidence"
    elif support_strength > 0:
        status = "evidence_supports_claim"
    elif contradiction_strength > 0:
        status = "evidence_contradicts_claim"
    else:
        status = "conflicted_evidence"

    total = support_strength + contradiction_strength
    balance = (abs(support_strength - contradiction_strength) / total) if total else 0.0
    evidence_index = round(min(100.0, total / 3.0 * 100.0) * balance, 2)

    canonical = {
        "claim": body.claim,
        "evidence": [
            item.model_dump() for item in sorted(unique.values(), key=lambda x: x.evidence_id)
        ],
        "duplicate_ids": duplicate_ids,
        "conflicting_ids": conflicting_ids,
        "conflicted_sources": conflicted_sources,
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
        "duplicate_evidence_ids_ignored": duplicate_ids,
        "conflicting_evidence_ids_excluded": conflicting_ids,
        "conflicted_sources_excluded": conflicted_sources,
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
            "Разобрать конфликтующие записи и проверить первичные источники."
            if status in ("mixed_evidence", "conflicted_evidence") else
            "Получить независимые первичные источники."
            if status == "insufficient_evidence" else
            "Проверить актуальность, подлинность и независимость источников."
        ),
        "limitations": [
            "Модуль не открывает и не проверяет URL или документы.",
            "Тип источника и независимая проверка указываются вызывающей стороной и не подтверждаются автоматически.",
            "Повторные записи одного источника не увеличивают его вес; конфликтующие позиции одного источника исключаются из направленного подсчёта.",
            "Повторное использование ID с различающимися данными приводит к исключению всех записей этого ID.",
            "Индекс не является вероятностью, гарантией истины или оценкой общего интеллекта.",
        ],
        "provider_calls": 0,
        "external_network_calls": 0,
        "persistent_data_written": False,
    }
