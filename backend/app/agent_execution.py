"""Bounded multi-step execution for VERSAL's task planner.

Safe, supported steps run sequentially. Confirmation-gated or unavailable steps
are reported as blocked instead of being simulated. Code artifacts are saved to
the session-owned project workspace and are never executed on the API host.
"""
from fastapi import APIRouter, Depends, HTTPException
import time
from pydantic import BaseModel, Field

from .universal_task_executor import (
    capability_block_reason, execute_registered_step, executor_manifest,
)
from .project_workspaces import ProjectCreate, create_project
from .security import auth
from .session_authorization import account_session_auth
from .living_brain import update_step_run

router = APIRouter(prefix="/v1/agent", tags=["intelligence"])


class ExecutePlanIn(BaseModel):
    task_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=128)


def select_executable_steps(steps: object) -> tuple[list[dict], list[dict]]:
    """Partition steps and fail closed when persisted plan structure is invalid."""
    ready, blocked = [], []
    if not isinstance(steps, list):
        return ready, [{
            "step_number": None,
            "status": "blocked",
            "reason": "Список шагов плана повреждён или имеет неверный формат.",
        }]
    if len(steps) > 12:
        return ready, [{
            "step_number": None,
            "status": "blocked",
            "reason": "План содержит больше 12 шагов и не может быть безопасно выполнен.",
        }]
    if not steps:
        return ready, [{
            "step_number": None,
            "status": "blocked",
            "reason": "Сохранённый план не содержит шагов.",
        }]

    seen_numbers = set()
    for step in steps:
        if not isinstance(step, dict):
            continue
        number = step.get("number")
        if (
            isinstance(number, bool)
            or not isinstance(number, int)
            or not 1 <= number <= 12
            or number in seen_numbers
        ):
            return ready, [{
                "step_number": None,
                "status": "blocked",
                "reason": "Нумерация шагов плана повреждена: номера должны быть уникальными целыми числами от 1 до 12.",
            }]
        seen_numbers.add(number)

    outcomes = {}
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            blocked.append({
                "step_number": index + 1,
                "status": "blocked",
                "reason": "Шаг плана повреждён: ожидался объект шага.",
            })
            continue
        number = step.get("number")
        dependencies = step.get("depends_on", [])
        if not isinstance(dependencies, list):
            dependencies = ["invalid"]
        unavailable = [
            dependency for dependency in dependencies
            if isinstance(dependency, bool)
            or not isinstance(dependency, int)
            or outcomes.get(dependency) != "ready"
        ]
        reason = (
            "Предварительный шаг отсутствует или заблокирован."
            if unavailable else capability_block_reason(step)
        )
        if reason:
            blocked.append({
                "step_number": number, "status": "blocked", "reason": reason,
            })
            if isinstance(number, int) and not isinstance(number, bool):
                outcomes[number] = "blocked"
        else:
            ready.append(step)
            if isinstance(number, int) and not isinstance(number, bool):
                outcomes[number] = "ready"
    return ready, blocked


def unmet_dependencies(step: dict, completed_step_numbers: set[int]) -> list[object]:
    """List prerequisites that have not completed successfully."""
    dependencies = step.get("depends_on", [])
    if not isinstance(dependencies, list):
        return ["invalid"]
    return [
        dependency for dependency in dependencies
        if isinstance(dependency, bool)
        or not isinstance(dependency, int)
        or dependency not in completed_step_numbers
    ]


def completed_step_records(rows: list[dict]) -> dict[int, dict]:
    """Index previously completed step runs so a retried batch does not repeat work."""
    completed = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("status") != "completed":
            continue
        try:
            step_number = int(row.get("step_number"))
        except (TypeError, ValueError, OverflowError):
            continue
        if 1 <= step_number <= 12:
            completed[step_number] = {
                "run_id": row.get("id"),
            }
    return completed


def coding_steps_requiring_execution(coding_steps: list[dict], completed_records: dict[int, dict]) -> list[dict]:
    """Return coding steps not already completed, avoiding empty retry workspaces."""
    return [
        step for step in coding_steps
        if step.get("number") not in completed_records
    ]


def final_task_status(completed: int, attempted: int, blocked: int) -> str:
    """Legacy batch-local status helper retained for compatibility."""
    if attempted == 0:
        return "planned"
    return "completed" if completed == attempted and blocked == 0 else "failed"


def resolve_task_status_from_ledger(
    ready_step_numbers: set[int], run_rows: list[dict], active_claim_count: int,
    blocked_count: int = 0,
) -> str:
    """Keep tasks open while any step is running or still held by a live claim."""
    if active_claim_count > 0:
        return "planned"
    completed_steps: set[int] = set()
    failed_steps: set[int] = set()
    running_steps: set[int] = set()
    for row in run_rows:
        try:
            number = int(row.get("step_number"))
        except (TypeError, ValueError, OverflowError):
            continue
        status = row.get("status")
        if status == "completed":
            completed_steps.add(number)
        elif status == "failed":
            failed_steps.add(number)
        elif status == "running":
            running_steps.add(number)
    # A previous interrupted attempt may remain in the ledger after a later
    # successful retry. A completed record supersedes that old running row.
    if running_steps - completed_steps:
        return "planned"
    terminal_steps = completed_steps | failed_steps
    # A batch may be between sequential steps when another request checks the
    # ledger. Missing terminal records mean the task is still open, even if a
    # different step previously failed or the local request saw a busy claim.
    if not ready_step_numbers.issubset(terminal_steps):
        return "planned"
    if blocked_count > 0:
        return "failed"
    if ready_step_numbers.issubset(completed_steps):
        return "completed"
    return "failed"



def assess_execution_evidence(capability: str, result: object) -> dict:
    """Describe what the executor actually checked, without overstating completion."""
    payload = result.get("result") if isinstance(result, dict) else None
    if capability == "mathematical_reasoning" and isinstance(payload, dict):
        expected_match = payload.get("expected_match")
        status = (
            "calculation_verified" if expected_match is True else
            "calculation_mismatch" if expected_match is False else
            "calculation_completed"
        )
        return {
            "status": status,
            "scope": "bounded_deterministic_expression",
            "independent_verification": expected_match is True,
            "checks": ["expression_evaluated", "expected_value_compared"] if expected_match is not None else ["expression_evaluated"],
            "limitations": [
                "Проверено только заданное выражение и указанный ожидаемый результат; корректность исходных данных не подтверждается."
            ],
        }
    if capability == "runtime_inspection" and isinstance(payload, dict):
        return {
            "status": "runtime_snapshot_captured",
            "scope": "current_api_process_only",
            "independent_verification": True,
            "checks": ["runtime_snapshot_returned"],
            "limitations": ["Не подтверждает корректность пользовательской задачи или всего хоста."],
        }
    if capability == "coding" and isinstance(payload, dict):
        validation = payload.get("validation")
        if isinstance(validation, dict) and validation.get("check") == "python_ast_parse":
            valid = validation.get("valid") is True
            return {
                "status": "syntax_validated" if valid else "syntax_check_failed",
                "scope": "generated_python_file",
                "independent_verification": False,
                "checks": ["python_ast_parse"],
                "limitations": ["Синтаксическая проверка не запускает код и не доказывает его функциональную корректность."],
            }
        return {
            "status": "artifact_saved_only",
            "scope": "session_project_workspace",
            "independent_verification": False,
            "checks": ["workspace_file_saved"],
            "limitations": ["Файл не запускался; семантическая и функциональная корректность не проверялась."],
        }
    if capability == "research":
        return {
            "status": "model_output_unverified",
            "scope": "research_response",
            "independent_verification": False,
            "checks": [],
            "limitations": ["Ссылки и утверждения требуют отдельной проверки источников."],
        }
    if capability == "conversation":
        return {
            "status": "model_output_unverified",
            "scope": "conversation_response",
            "independent_verification": False,
            "checks": [],
            "limitations": ["Ответ модели не является независимым подтверждением фактов."],
        }
    return {
        "status": "execution_evidence_unavailable",
        "scope": "unknown",
        "independent_verification": False,
        "checks": [],
        "limitations": ["Исполнитель не предоставил проверяемые сведения."],
    }



def effective_step_status(execution_status: str, verification: dict) -> str:
    """Do not count a generated Python artifact with a failed syntax check as complete."""
    if execution_status == "completed" and isinstance(verification, dict):
        if verification.get("status") == "syntax_check_failed":
            return "failed"
    return execution_status


def summarize_verification(results: list[dict]) -> dict:
    counts = {}
    for item in results:
        evidence = item.get("verification")
        status = evidence.get("status") if isinstance(evidence, dict) else (
            "not_executed" if item.get("status") == "blocked" else
            "execution_failed" if item.get("status") == "failed" else "not_assessed"
        )
        counts[status] = counts.get(status, 0) + 1
    return {
        "counts": counts,
        "independently_verified_task_completion": False,
        "note": "Статус выполнения и статус проверки результата — разные показатели.",
    }

def workspace_path_for_step(step: dict) -> str:
    description = str(step.get("description", "")).casefold()
    deliverable = str(step.get("deliverable", "")).casefold()
    is_code = any(word in description + " " + deliverable for word in (
        "код", "программ", "скрипт", "python", "javascript", "typescript", "приложен", "api", "функци"
    ))
    suffix = ".py" if is_code else ".md"
    return f"generated/step-{int(step.get('number', 1)):02d}{suffix}"


@router.post("/execute-plan", dependencies=[Depends(account_session_auth)])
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
            "verification": summarize_verification(results),
            "message": "В плане нет шагов, которые можно выполнить без дополнительного подключения или подтверждения.",
        }

    coding_steps = [step for step in ready if step.get("capability") == "coding"]

    with connect() as db:
        previous_runs = db.execute(
            "SELECT id, step_number, status FROM agent_step_runs "
            "WHERE task_id = ? AND session_id = ? AND status = 'completed' "
            "ORDER BY created_at",
            (body.task_id, body.session_id),
        ).fetchall()
    completed_records = completed_step_records([dict(item) for item in previous_runs])

    project = None
    if coding_steps_requiring_execution(coding_steps, completed_records):
        project = create_project(ProjectCreate(
            session_id=body.session_id,
            title=("VERSAL task: " + str(plan.get("title") or row["task"]))[:120],
            description="Автоматически созданное рабочее пространство задачи VERSAL.",
            goal=str(row["task"])[:2000],
        ))

    completed = 0
    completed_step_numbers = set()
    for step in ready:
        if unmet_dependencies(step, completed_step_numbers):
            results.append({
                "step_number": step.get("number"),
                "status": "blocked",
                "capability": step.get("capability"),
                "reason": "Предварительный шаг не завершился успешно; зависимое действие пропущено.",
            })
            continue
        previous = completed_records.get(step.get("number"))
        if previous:
            results.append({
                "step_number": step["number"],
                "status": "completed",
                "capability": step.get("capability"),
                "result": {
                    "reused_existing_run": True,
                    "previous_run_id": previous.get("run_id"),
                },
                "verification": {
                    "status": "previous_execution_record_reused",
                    "scope": "existing_step_run_record",
                    "independent_verification": False,
                    "checks": ["completed_run_record_found"],
                    "limitations": [
                        "Повторно использована запись успешного выполнения; содержимое результата заново не проверялось."
                    ],
                },
            })
            completed += 1
            completed_step_numbers.add(step.get("number"))
            continue
        capability = step.get("capability")
        file_path = workspace_path_for_step(step) if capability == "coding" else None
        try:
            result = execute_registered_step(
                step=step,
                task_id=body.task_id,
                step_number=int(step["number"]),
                session_id=body.session_id,
                project_id=project["id"] if project else None,
                file_path=file_path,
            )
            verification = assess_execution_evidence(capability, result)
            run_id = result.get("run_id")
            step_status = effective_step_status(result.get("status", "completed"), verification)
            if isinstance(run_id, str) and result.get("status") == "completed":
                update_step_run(
                    run_id, step_status,
                    json.dumps({
                        "result": result.get("result"),
                        "verification": verification,
                    }, ensure_ascii=False),
                )
            results.append({
                "step_number": step["number"],
                "status": step_status,
                "capability": capability,
                "result": result.get("result"),
                "verification": verification,
            })
            if step_status == "completed":
                completed += 1
                completed_step_numbers.add(step.get("number"))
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
    # Finalize under the same immediate write lock used by step claiming. This
    # prevents a new worker from claiming a step between the idle check and the
    # task status transition.
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        active_claims = db.execute(
            "SELECT COUNT(*) AS count FROM agent_step_execution_claims "
            "WHERE task_id = ? AND session_id = ? AND lease_expires_at > ?",
            (body.task_id, body.session_id, int(time.time())),
        ).fetchone()["count"]
        persisted_runs = db.execute(
            "SELECT step_number, status FROM agent_step_runs "
            "WHERE task_id = ? AND session_id = ? ORDER BY created_at, id",
            (body.task_id, body.session_id),
        ).fetchall()
        task_status = resolve_task_status_from_ledger(
            {int(step["number"]) for step in ready},
            [dict(item) for item in persisted_runs],
            int(active_claims), blocked_count,
        )
        if task_status != "planned":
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
        "verification": summarize_verification(results),
        "safety": {
            "confirmation_gated_steps_skipped": True,
            "unsupported_steps_skipped": True,
            "generated_code_executed_on_server": False,
            "production_changes_performed": False,
        },
    }



@router.get("/executor/capabilities", dependencies=[Depends(auth)])
def universal_executor_capabilities():
    """Expose the real adapter coverage, not just planner capability labels."""
    return executor_manifest()
