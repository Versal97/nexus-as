"""Bounded multi-step execution for VERSAL's task planner.

Safe, supported steps run sequentially. Confirmation-gated or unavailable steps
are reported as blocked instead of being simulated. Code artifacts are saved to
the session-owned project workspace and are never executed on the API host.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .agent_orchestrator import (
    ExecuteStepIn, EXECUTABLE_CAPABILITIES, execute_step, execution_block_reason,
)
from .project_workspaces import ProjectCreate, create_project
from .security import auth

router = APIRouter(prefix="/v1/agent", tags=["intelligence"])


class ExecutePlanIn(BaseModel):
    task_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=128)


def select_executable_steps(steps: list[dict]) -> tuple[list[dict], list[dict]]:
    """Partition plan steps without silently promoting unsupported actions."""
    ready, blocked = [], []
    for step in steps[:12]:
        if not isinstance(step, dict):
            continue
        reason = execution_block_reason(step)
        if reason:
            blocked.append({"step_number": step.get("number"), "status": "blocked", "reason": reason})
        else:
            ready.append(step)
    return ready, blocked


def final_task_status(completed: int, attempted: int, blocked: int) -> str:
    """Close the task ledger only after the execution batch has a terminal outcome."""
    if attempted == 0:
        return "planned"
    return "completed" if completed == attempted and blocked == 0 else "failed"


def workspace_path_for_step(step: dict) -> str:
    description = str(step.get("description", "")).casefold()
    deliverable = str(step.get("deliverable", "")).casefold()
    is_code = any(word in description + " " + deliverable for word in (
        "код", "программ", "скрипт", "python", "javascript", "typescript", "приложен", "api", "функци"
    ))
    suffix = ".py" if is_code else ".md"
    return f"generated/step-{int(step.get('number', 1)):02d}{suffix}"


@router.post("/execute-plan", dependencies=[Depends(auth)])
def execute_plan(body: ExecutePlanIn):
    """Execute every currently supported, non-confirmation-gated step in order."""
    from .db import connect
    import json

    with connect() as db:
        row = db.execute(
            "SELECT task, plan_json, status FROM agent_tasks WHERE id = ? AND session_id = ?",
            (body.task_id, body.session_id),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Задача не найдена в этой сессии.")
    if row["status"] != "planned":
        raise HTTPException(409, "Эта задача уже закрыта.")
    try:
        plan = json.loads(row["plan_json"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(500, "Сохранённый план повреждён.") from exc
    steps = plan.get("steps", []) if isinstance(plan, dict) else []
    ready, results = select_executable_steps(steps)
    if not ready:
        return {
            "task_id": body.task_id, "status": "partially_blocked",
            "executed": 0, "results": results,
            "message": "В плане нет шагов, которые можно выполнить без дополнительного подключения или подтверждения.",
        }

    coding_steps = [step for step in ready if step.get("capability") == "coding"]
    project = None
    if coding_steps:
        project = create_project(ProjectCreate(
            session_id=body.session_id,
            title=("VERSAL task: " + str(plan.get("title") or row["task"]))[:120],
            description="Автоматически созданное рабочее пространство задачи VERSAL.",
            goal=str(row["task"])[:2000],
        ))

    completed = 0
    for step in ready:
        capability = step.get("capability")
        file_path = workspace_path_for_step(step) if capability == "coding" else None
        try:
            result = execute_step(ExecuteStepIn(
                task_id=body.task_id,
                step_number=int(step["number"]),
                session_id=body.session_id,
                project_id=project["id"] if project else None,
                file_path=file_path,
            ))
            results.append({
                "step_number": step["number"],
                "status": result.get("status", "completed"),
                "capability": capability,
                "result": result.get("result"),
            })
            if result.get("status") == "completed":
                completed += 1
        except HTTPException as exc:
            results.append({
                "step_number": step.get("number"), "status": "failed",
                "capability": capability, "reason": exc.detail,
            })
        except Exception as exc:
            results.append({
                "step_number": step.get("number"), "status": "failed",
                "capability": capability, "reason": type(exc).__name__,
            })

    blocked_count = sum(item.get("status") == "blocked" for item in results)
    failed_count = sum(item.get("status") == "failed" for item in results)
    task_status = final_task_status(completed, len(ready), blocked_count)
    if task_status != "planned":
        with connect() as db:
            db.execute(
                "UPDATE agent_tasks SET status = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND session_id = ? AND status = 'planned'",
                (task_status, body.task_id, body.session_id),
            )
    return {
        "task_id": body.task_id,
        "status": "completed" if task_status == "completed" else "partially_completed",
        "task_status": task_status,
        "executed": completed,
        "failed": failed_count,
        "blocked": blocked_count,
        "project": project,
        "results": results,
        "safety": {
            "confirmation_gated_steps_skipped": True,
            "unsupported_steps_skipped": True,
            "generated_code_executed_on_server": False,
            "production_changes_performed": False,
        },
    }
