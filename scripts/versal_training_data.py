"""Strict, dependency-light validation for curated VERSAL fine-tuning datasets."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ALLOWED_ROLES = {"system", "user", "assistant"}


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if source.is_symlink() or not source.is_file():
        raise ValueError("Dataset must be an existing regular file, not a symlink.")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    with source.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                item = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}.") from exc
            normalized = validate_example(item, line_number)
            fingerprint = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
            if fingerprint not in seen:
                seen.add(fingerprint)
                rows.append(normalized)
    if len(rows) < 10:
        raise ValueError("At least 10 unique, valid curated examples are required.")
    return rows


def validate_example(item: Any, line_number: int = 1) -> dict[str, Any]:
    if not isinstance(item, dict) or set(item) != {"messages"}:
        raise ValueError(f"Line {line_number}: expected exactly one 'messages' field.")
    messages = item["messages"]
    if not isinstance(messages, list) or len(messages) < 2:
        raise ValueError(f"Line {line_number}: messages must contain at least user and assistant.")
    normalized = []
    for message in messages:
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            raise ValueError(f"Line {line_number}: each message needs role and content only.")
        role, content = message["role"], message["content"]
        if role not in ALLOWED_ROLES or not isinstance(content, str) or not content.strip():
            raise ValueError(f"Line {line_number}: invalid role or empty content.")
        if len(content) > 20000:
            raise ValueError(f"Line {line_number}: message exceeds 20,000 characters.")
        normalized.append({"role": role, "content": content.strip()})
    if normalized[-1]["role"] != "assistant":
        raise ValueError(f"Line {line_number}: final message must be from assistant.")
    if not any(m["role"] == "user" for m in normalized):
        raise ValueError(f"Line {line_number}: at least one user message is required.")
    previous = None
    for message in normalized:
        if message["role"] == "assistant" and previous != "user":
            raise ValueError(f"Line {line_number}: assistant turn must follow a user turn.")
        previous = message["role"]
    return {"messages": normalized}


def split_dataset(rows: list[dict[str, Any]], validation_fraction: float = 0.1):
    if len(rows) < 10 or not 0.05 <= validation_fraction <= 0.2:
        raise ValueError("Need at least 10 examples and validation_fraction between 0.05 and 0.2.")
    ordered = sorted(rows, key=lambda row: json.dumps(row, ensure_ascii=False, sort_keys=True))
    validation_count = max(1, round(len(ordered) * validation_fraction))
    validation = ordered[:validation_count]
    training = ordered[validation_count:]
    if not training or not validation:
        raise ValueError("Dataset split produced an empty partition.")
    return training, validation
