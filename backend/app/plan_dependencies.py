"""Dependency-aware validation for bounded VERSAL agent plans.

Step dependencies are expressed using the 1-based positions in the model's raw
steps array. The validator rejects dangling references and cycles, then returns
a stable topological order with dependencies remapped to normalized step numbers.
"""
import heapq


def normalize_plan_steps(raw_steps: object, capabilities: set[str], limit: int = 12) -> list[dict]:
    if not isinstance(raw_steps, list):
        raise ValueError("Поле steps должно быть массивом.")

    nodes = []
    raw_to_compact = {}
    for raw_index, item in enumerate(raw_steps[:limit], start=1):
        if not isinstance(item, dict):
            continue
        description = str(item.get("description", "")).strip()[:500]
        if not description:
            continue
        compact_number = len(nodes) + 1
        raw_to_compact[raw_index] = compact_number
        requested_capability = item.get("capability")
        capability = (
            requested_capability
            if isinstance(requested_capability, str) and requested_capability in capabilities
            else "conversation"
        )
        nodes.append({
            "number": compact_number,
            "description": description,
            "deliverable": str(item.get("deliverable", "")).strip()[:300],
            "capability": capability,
            "requires_confirmation": bool(item.get("requires_confirmation", False)),
            "raw_index": raw_index,
            "raw_dependencies": item.get("depends_on", []),
        })

    if not nodes:
        raise ValueError("Модель не вернула ни одного проверяемого шага.")

    by_number = {node["number"]: node for node in nodes}
    indegree = {node["number"]: 0 for node in nodes}
    outgoing = {node["number"]: [] for node in nodes}

    for node in nodes:
        raw_dependencies = node.pop("raw_dependencies")
        if raw_dependencies is None:
            raw_dependencies = []
        if not isinstance(raw_dependencies, list) or len(raw_dependencies) > limit:
            raise ValueError("Зависимости шага должны быть коротким массивом номеров.")
        dependencies = []
        for raw_dependency in raw_dependencies:
            if isinstance(raw_dependency, bool) or not isinstance(raw_dependency, int):
                raise ValueError("Номер зависимости должен быть целым числом.")
            dependency = raw_to_compact.get(raw_dependency)
            if dependency is None:
                raise ValueError("Зависимость ссылается на отсутствующий или пустой шаг.")
            if dependency == node["number"]:
                raise ValueError("Шаг не может зависеть от самого себя.")
            if dependency not in dependencies:
                dependencies.append(dependency)
        node["dependencies"] = dependencies
        indegree[node["number"]] = len(dependencies)
        for dependency in dependencies:
            outgoing[dependency].append(node["number"])

    # Stable Kahn ordering: among currently-ready steps, keep original order.
    ready = [node["number"] for node in nodes if indegree[node["number"]] == 0]
    heapq.heapify(ready)
    ordered = []
    while ready:
        current = heapq.heappop(ready)
        ordered.append(current)
        for dependent in outgoing[current]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(ready, dependent)

    if len(ordered) != len(nodes):
        raise ValueError("В зависимостях шагов обнаружен цикл.")

    new_number = {old_number: index for index, old_number in enumerate(ordered, start=1)}
    normalized = []
    for old_number in ordered:
        node = by_number[old_number]
        normalized.append({
            "number": new_number[old_number],
            "description": node["description"],
            "deliverable": node["deliverable"],
            "capability": node["capability"],
            "requires_confirmation": node["requires_confirmation"],
            "depends_on": sorted(new_number[value] for value in node["dependencies"]),
        })
    return normalized
