"""Dependency-aware validation for bounded VERSAL agent plans.

Step dependencies are expressed using the 1-based positions in the model's raw
steps array. The validator rejects dangling references and cycles, then returns
a stable topological order with dependencies remapped to normalized step numbers.
"""
import heapq
import math


def _finite_number(value: int | float) -> bool:
    try:
        return math.isfinite(float(value))
    except (OverflowError, TypeError, ValueError):
        return False


def _normalize_calculation(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Для математического шага нужен объект calculation.")
    expression = value.get("expression")
    if not isinstance(expression, str) or not expression.strip() or len(expression) > 500:
        raise ValueError("Математическое выражение должно содержать от 1 до 500 символов.")
    variables = value.get("variables", {})
    if not isinstance(variables, dict) or len(variables) > 30:
        raise ValueError("Переменные должны быть объектом не более чем из 30 значений.")
    clean_variables = {}
    for name, number in variables.items():
        if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
            raise ValueError("Имя математической переменной некорректно.")
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            raise ValueError("Значения переменных должны быть числами.")
        if not _finite_number(number) or abs(number) > 1e100:
            raise ValueError("Значения переменных должны быть конечными и ограниченными.")
        clean_variables[name] = number
    expected = value.get("expected")
    if expected is not None:
        if isinstance(expected, bool) or not isinstance(expected, (int, float)) or not _finite_number(expected):
            raise ValueError("Ожидаемый результат должен быть конечным числом.")
        if abs(expected) > 1e100:
            raise ValueError("Ожидаемый результат превышает допустимый диапазон.")
    tolerance = value.get("tolerance", 1e-9)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
        raise ValueError("Допуск должен быть числом.")
    if not _finite_number(tolerance) or tolerance < 0 or tolerance > 1e6:
        raise ValueError("Допуск должен быть от 0 до 1000000.")
    return {
        "expression": expression.strip(),
        "variables": clean_variables,
        "expected": expected,
        "tolerance": tolerance,
    }


def normalize_plan_steps(raw_steps: object, capabilities: set[str], limit: int = 12) -> list[dict]:
    if not isinstance(raw_steps, list):
        raise ValueError("Поле steps должно быть массивом.")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Лимит шагов должен быть положительным целым числом.")
    if len(raw_steps) > limit:
        raise ValueError(f"Количество шагов превышает безопасный предел ({limit}).")

    nodes = []
    raw_to_compact = {}
    for raw_index, item in enumerate(raw_steps, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Шаг {raw_index} должен быть объектом.")
        raw_description = item.get("description", "")
        if not isinstance(raw_description, str):
            raise ValueError(f"Описание шага {raw_index} должно быть строкой.")
        if len(raw_description) > 500:
            raise ValueError(f"Описание шага {raw_index} превышает предел в 500 символов.")
        description = raw_description.strip()
        if not description:
            raise ValueError(f"Описание шага {raw_index} не может быть пустым: отсутствующий шаг нельзя использовать в зависимостях.")
        raw_deliverable = item.get("deliverable", "")
        if not isinstance(raw_deliverable, str):
            raise ValueError(f"Результат шага {raw_index} должен быть строкой.")
        if len(raw_deliverable) > 300:
            raise ValueError(f"Результат шага {raw_index} превышает предел в 300 символов.")
        compact_number = len(nodes) + 1
        raw_to_compact[raw_index] = compact_number
        requested_capability = item.get("capability", "conversation")
        if (
            not isinstance(requested_capability, str)
            or requested_capability not in capabilities
        ):
            raise ValueError(
                f"Возможность шага {raw_index} отсутствует в реестре разрешённых возможностей."
            )
        capability = requested_capability
        calculation = item.get("calculation")
        if capability == "mathematical_reasoning":
            calculation = _normalize_calculation(calculation)
        elif calculation is not None:
            raise ValueError("Поле calculation разрешено только для математического шага.")
        requires_confirmation = item.get("requires_confirmation", False)
        if not isinstance(requires_confirmation, bool):
            raise ValueError("requires_confirmation должен быть логическим значением true или false.")
        nodes.append({
            "number": compact_number,
            "description": description,
            "deliverable": raw_deliverable.strip(),
            "capability": capability,
            "requires_confirmation": requires_confirmation,
            "calculation": calculation,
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
            **({"calculation": node["calculation"]} if node["calculation"] is not None else {}),
            "depends_on": sorted(new_number[value] for value in node["dependencies"]),
        })
    return normalized
