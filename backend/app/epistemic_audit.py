"""Bounded epistemic diagnostics for VERSAL's explicit session world model.

This module audits structure and provenance labels only. It does not verify claims,
infer causation, or assign truth probabilities.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import math
from typing import Any


_CAUSAL_TYPES = {"causes", "caused_by", "triggers", "triggered_by", "precedes"}
_EVIDENCE_LABELS = {"observed", "source_supported", "hypothesis", "assumption"}
MAX_OBSERVATIONS = 500
MAX_RELATIONS = 1000
MAX_TEMPORAL_FACTS = 500


def _parse_time(value: Any):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except (TypeError, ValueError):
        return None


def _intervals_overlap(left: dict, right: dict) -> bool:
    left_start = _parse_time(left.get("valid_from"))
    right_start = _parse_time(right.get("valid_from"))
    left_end = _parse_time(left.get("valid_to"))
    right_end = _parse_time(right.get("valid_to"))
    if not left_start or not right_start:
        return False
    if left_end and right_start >= left_end:
        return False
    if right_end and left_start >= right_end:
        return False
    return True


def _causal_cycle_diagnostics(relations: list[dict], max_nodes: int = 500):
    graph = defaultdict(list)
    nodes = set()
    scan_truncated = False
    for row in relations[:MAX_RELATIONS]:
        relation_type = str(row.get("relation_type", "")).casefold()
        if relation_type not in _CAUSAL_TYPES:
            continue
        source = str(row.get("source_id", ""))
        target = str(row.get("target_id", ""))
        if not source or not target:
            continue
        new_nodes = {node for node in (source, target) if node not in nodes}
        if len(nodes) + len(new_nodes) > max_nodes:
            scan_truncated = True
            continue
        nodes.update(new_nodes)
        # Inverse relation labels describe the edge from the target back to
        # the source (for example, "B caused_by A" means A -> B).
        if relation_type in {"caused_by", "triggered_by"}:
            graph[target].append(source)
        else:
            graph[source].append(target)

    visiting = set()
    visited = set()
    cycles = []

    def visit(node, path):
        if node in visiting:
            start = path.index(node) if node in path else 0
            cycle = path[start:] + [node]
            signature = tuple(cycle)
            if len(cycles) < 20 and signature not in cycles:
                cycles.append(signature)
            return
        if node in visited:
            return
        visiting.add(node)
        for neighbor in graph.get(node, []):
            visit(neighbor, path + [node])
        visiting.remove(node)
        visited.add(node)

    for node in sorted(nodes):
        if node not in visited:
            visit(node, [])
    return {
        "causal_nodes_examined": len(nodes),
        "declared_cycle_count": len(cycles),
        "declared_cycles": [list(item) for item in cycles],
        "cycle_scan_truncated": scan_truncated,
    }


def build_epistemic_summary(
    observations: list[dict] | None = None,
    relations: list[dict] | None = None,
    facts: list[dict] | None = None,
    entity_ids: set[str] | None = None,
) -> dict:
    raw_observations = list(observations or [])
    raw_relations = list(relations or [])
    raw_facts = list(facts or [])
    observations = raw_observations[:MAX_OBSERVATIONS]
    relations = raw_relations[:MAX_RELATIONS]
    facts = raw_facts[:MAX_TEMPORAL_FACTS]
    entity_ids = set(entity_ids or ())

    def evidence_counts(rows):
        counts = Counter()
        for row in rows:
            label = str(row.get("evidence", "unknown"))
            counts[label if label in _EVIDENCE_LABELS else "unknown"] += 1
        return dict(sorted(counts.items()))

    conflicts = defaultdict(list)
    for fact in facts:
        key = str(fact.get("fact_key", "")).casefold()
        if key and str(fact.get("status", "")) == "conflict":
            conflicts[key].append(fact)
    for index, left in enumerate(facts):
        if str(left.get("status", "")) not in {"active", "confirmed"}:
            continue
        key = str(left.get("fact_key", "")).casefold()
        if not key:
            continue
        for right in facts[index + 1:]:
            if str(right.get("status", "")) not in {"active", "confirmed"}:
                continue
            if str(right.get("fact_key", "")).casefold() != key:
                continue
            if str(right.get("fact_value", "")).casefold() == str(left.get("fact_value", "")).casefold():
                continue
            if _intervals_overlap(left, right):
                conflicts[key].extend((left, right))

    unique_conflicts = {}
    for key, rows in conflicts.items():
        seen = set()
        values = []
        for row in rows:
            value = str(row.get("fact_value", ""))[:240]
            if value not in seen:
                seen.add(value)
                values.append(value)
        unique_conflicts[key] = values[:8]

    relation_confidence = Counter()
    orphan_relations = 0
    self_relations = 0
    for relation in relations:
        try:
            confidence = float(relation.get("confidence", 0.5))
        except (TypeError, ValueError):
            confidence = 0.5
        if not math.isfinite(confidence) or confidence < 0.0 or confidence > 1.0:
            relation_confidence["invalid_declared_confidence"] += 1
        elif confidence < 0.4:
            relation_confidence["low_declared_confidence"] += 1
        elif confidence < 0.7:
            relation_confidence["medium_declared_confidence"] += 1
        else:
            relation_confidence["high_declared_confidence"] += 1
        source = str(relation.get("source_id", ""))
        target = str(relation.get("target_id", ""))
        if source and target and entity_ids and (source not in entity_ids or target not in entity_ids):
            orphan_relations += 1
        if source and source == target:
            self_relations += 1

    cycles = _causal_cycle_diagnostics(raw_relations)
    return {
        "version": "1.1",
        "scope": "current_session_only",
        "record_counts": {
            "observations": len(observations),
            "relations": len(relations),
            "temporal_facts": len(facts),
        },
        "input_truncation": {
            "observations": len(raw_observations) > MAX_OBSERVATIONS,
            "relations": len(raw_relations) > MAX_RELATIONS,
            "temporal_facts": len(raw_facts) > MAX_TEMPORAL_FACTS,
            "omitted_records": {
                "observations": max(0, len(raw_observations) - MAX_OBSERVATIONS),
                "relations": max(0, len(raw_relations) - MAX_RELATIONS),
                "temporal_facts": max(0, len(raw_facts) - MAX_TEMPORAL_FACTS),
            },
        },
        "evidence_distribution": {
            "observations": evidence_counts(observations),
            "relations": evidence_counts(relations),
            "temporal_facts": evidence_counts(facts),
        },
        "relation_confidence_distribution": dict(sorted(relation_confidence.items())),
        "structural_diagnostics": {
            "orphan_relations": orphan_relations,
            "self_relations": self_relations,
            **cycles,
        },
        "temporal_conflicts": [
            {"fact_key": key, "competing_values": values}
            for key, values in sorted(unique_conflicts.items())
        ],
        "epistemic_policy": {
            "claims_independently_verified": False,
            "confidence_is_calibrated_probability": False,
            "causation_inferred": False,
            "cycles_are_structural_warnings_not_proof_of_falsehood": True,
            "conflicts_auto_resolved": False,
        },
    }
