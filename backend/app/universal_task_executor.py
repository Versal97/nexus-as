"""Universal, policy-enforced entry point for VERSAL task execution.

This module does not invent capabilities. It routes only to adapters that are
already implemented in the application, and reports every other capability as
planning-only. New adapters must be explicitly implemented and tested here.
"""
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from .agent_orchestrator import (
    CAPABILITIES,
    EXECUTABLE_CAPABILITIES,
    DETERMINISTIC_EXECUTABLE_CAPABILITIES,
    ExecuteStepIn,
    execute_step,
    execution_block_reason,
)

MAX_PLAN_STEPS = 12

# These adapters delegate to the existing, reviewed execution endpoint. Keeping
# the registry explicit prevents a planner label from granting new permissions.
def _existing_agent_adapter(
    *,
    task_id: str,
    step_number: int,
    session_id: str,
    project_id: str | None,
    file_path: str | None,
) -> dict:
    return execute_step(ExecuteStepIn(
        task_id=task_id,
        step_number=step_number,
        session_id=session_id,
        project_id=project_id,
        file_path=file_path,
    ))


ExecutorAdapter = Callable[..., dict]
_EXECUTOR_ADAPTERS: dict[str, ExecutorAdapter] = {
    capability: _existing_agent_adapter
    for capability in sorted(EXECUTABLE_CAPABILITIES)
}
_EXECUTOR_ADAPTERS.update({
    capability: _existing_agent_adapter
    for capability in sorted(DETERMINISTIC_EXECUTABLE_CAPABILITIES)
})


def capability_block_reason(step: object) -> str | None:
    """Return a fail-closed reason when a step has no approved executor."""
    if not isinstance(step, dict):
        return "Некорректный шаг задачи."
    reason = execution_block_reason(step)
    if reason:
        return reason
    capability = step.get("capability")
    if capability not in _EXECUTOR_ADAPTERS:
        return "Для этой возможности не зарегистрирован исполнитель."
    return None


def execute_registered_step(
    *,
    step: dict,
    task_id: str,
    step_number: int,
    session_id: str,
    project_id: str | None = None,
    file_path: str | None = None,
) -> dict:
    """Dispatch one step through its explicitly registered safe adapter."""
    reason = capability_block_reason(step)
    if reason:
        raise HTTPException(status_code=409, detail=reason)

    capability = step.get("capability")
    adapter = _EXECUTOR_ADAPTERS.get(capability)
    if adapter is None:
        raise HTTPException(
            status_code=409,
            detail="Возможность не подключена к универсальному исполнителю.",
        )

    result = adapter(
        task_id=task_id,
        step_number=step_number,
        session_id=session_id,
        project_id=project_id,
        file_path=file_path,
    )
    if not isinstance(result, dict):
        raise HTTPException(
            status_code=502,
            detail="Исполнитель вернул результат неподдерживаемого формата.",
        )
    if result.get("capability") != capability:
        raise HTTPException(
            status_code=502,
            detail="Исполнитель вернул результат для другой возможности.",
        )
    if result.get("status") not in {"completed", "failed", "blocked"}:
        raise HTTPException(
            status_code=502,
            detail="Исполнитель не вернул допустимый конечный статус.",
        )
    return result


def executor_manifest() -> dict[str, Any]:
    """Describe real executor coverage separately from planner labels."""
    items = []
    for capability in CAPABILITIES:
        capability_id = capability.get("id")
        connected = capability_id in _EXECUTOR_ADAPTERS
        items.append({
            **capability,
            "executor_status": "connected" if connected else "planning_only",
            "executable_now": connected,
        })
    return {
        "engine": "VERSAL UNIVERSAL TASK EXECUTOR",
        "version": 1,
        "max_plan_steps": MAX_PLAN_STEPS,
        "capabilities": items,
        "connected_adapters": sorted(EXECUTABLE_CAPABILITIES),
        "deterministic_adapters": sorted(DETERMINISTIC_EXECUTABLE_CAPABILITIES),
        "execution_policy": {
            "confirmation_required_for_gated_steps": True,
            "unsupported_capabilities_fail_closed": True,
            "automatic_retries": False,
            "arbitrary_shell_execution": False,
            "arbitrary_python_execution": False,
            "generated_code_runs_on_api_host": False,
            "unreviewed_production_changes": False,
            "paid_providers_enabled_by_this_module": False,
        },
        "limitations": [
            "Наличие возможности в планировщике не означает, что для неё подключён исполнитель.",
            "Детерминированные локальные адаптеры перечислены отдельно от адаптеров, использующих модель.",
            "Новые внешние инструменты требуют отдельного адаптера, разрешений и тестов.",
            "Финансовые, разрушительные и необратимые действия требуют отдельного подтверждения.",
        ],
    }
