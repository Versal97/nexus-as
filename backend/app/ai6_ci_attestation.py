"""Commit-bound AI6 isolated-CI attestations.

Only a trusted service principal can publish evidence. Evidence becomes active
only when its commit SHA matches the code currently running on Render.
"""
import json
import os
import re
from typing import Any

from fastapi import HTTPException

from .db import connect

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_REPO_RUN_PREFIX = "https://github.com/Versal97/nexus-as/actions/runs/"


def _is_sha(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA_RE.fullmatch(value))


def _exit_zero(value: Any) -> bool:
    return not isinstance(value, bool) and (value == 0 or value == "0")


def init_ai6_ci_attestation_db() -> None:
    with connect() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS ai6_ci_attestations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                commit_sha TEXT NOT NULL,
                baseline_sha TEXT NOT NULL,
                workflow_run_id INTEGER NOT NULL,
                workflow_run_url TEXT NOT NULL,
                artifact_sha256 TEXT NOT NULL,
                validated_adapter_ids_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(commit_sha, workflow_run_id)
            )
            """
        )
        db.execute(
            "CREATE INDEX IF NOT EXISTS ai6_ci_attestations_commit "
            "ON ai6_ci_attestations(commit_sha, id DESC)"
        )


def store_ai6_ci_attestation(
    principal: dict,
    payload: dict,
    expected_adapter_ids: list[str],
) -> dict:
    if not isinstance(principal, dict) or principal.get("type") != "service":
        raise HTTPException(403, "Только доверенный CI service principal может публиковать AI6 attestation.")
    if not isinstance(payload, dict):
        raise HTTPException(422, "Некорректный формат CI attestation.")

    commit_sha = payload.get("candidate_sha")
    baseline_sha = payload.get("baseline_sha")
    run_id = payload.get("workflow_run_id")
    run_url = payload.get("workflow_run_url")
    artifact_sha256 = payload.get("artifact_sha256")
    adapter_ids = payload.get("validated_adapter_ids")

    if not _is_sha(commit_sha) or not _is_sha(baseline_sha) or commit_sha == baseline_sha:
        raise HTTPException(422, "CI attestation требует два различных корректных commit SHA.")
    if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id <= 0:
        raise HTTPException(422, "CI attestation требует положительный workflow_run_id.")
    if run_url != _REPO_RUN_PREFIX + str(run_id):
        raise HTTPException(422, "Workflow URL не соответствует доверенному репозиторию и run ID.")
    if not isinstance(artifact_sha256, str) or not _DIGEST_RE.fullmatch(artifact_sha256):
        raise HTTPException(422, "CI attestation требует SHA-256 артефакта.")
    if (
        not isinstance(expected_adapter_ids, list)
        or len(expected_adapter_ids) != 12
        or any(not isinstance(item, str) or not item for item in expected_adapter_ids)
        or len(set(expected_adapter_ids)) != 12
    ):
        raise HTTPException(409, "Реестр AI6 должен содержать ровно 12 уникальных адаптеров.")
    if (
        not isinstance(adapter_ids, list)
        or len(adapter_ids) != 12
        or any(not isinstance(item, str) or not item for item in adapter_ids)
        or len(set(adapter_ids)) != 12
        or sorted(adapter_ids) != sorted(expected_adapter_ids)
    ):
        raise HTTPException(409, "CI evidence не подтверждает полный набор из 12 адаптеров.")

    required_success = (
        "baseline_exit_code",
        "candidate_exit_code",
        "candidate_full_suite_exit_code",
        "candidate_javascript_exit_code",
    )
    if any(not _exit_zero(payload.get(key)) for key in required_success):
        raise HTTPException(409, "CI attestation отклонена: baseline, candidate или JavaScript checks не прошли.")
    if payload.get("change_boundary_outcome") != "success":
        raise HTTPException(409, "CI attestation отклонена: change-boundary check не прошёл.")
    if payload.get("candidate_full_suite_includes_new_tests") is not True:
        raise HTTPException(409, "CI attestation отклонена: полный набор новых тестов не подтверждён.")
    if payload.get("baseline_checkout_suite_executed") is not True or payload.get("candidate_full_suite_executed") is not True:
        raise HTTPException(409, "CI attestation требует фактического запуска baseline и candidate suites.")
    if payload.get("runner") != "ephemeral_github_hosted_runner":
        raise HTTPException(409, "CI attestation требует ephemeral GitHub-hosted runner.")
    if payload.get("network_isolated_test_container") is not True:
        raise HTTPException(409, "CI attestation требует изолированный тестовый контейнер.")
    if payload.get("production_secrets_provided") is not False:
        raise HTTPException(409, "CI attestation не может включать production secrets.")
    if payload.get("automatic_merge") is not False or payload.get("automatic_deployment") is not False:
        raise HTTPException(409, "CI attestation не может разрешать автоматический merge/deploy.")

    init_ai6_ci_attestation_db()
    with connect() as db:
        db.execute(
            """
            INSERT INTO ai6_ci_attestations (
                commit_sha, baseline_sha, workflow_run_id, workflow_run_url,
                artifact_sha256, validated_adapter_ids_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(commit_sha, workflow_run_id) DO UPDATE SET
                baseline_sha=excluded.baseline_sha,
                workflow_run_url=excluded.workflow_run_url,
                artifact_sha256=excluded.artifact_sha256,
                validated_adapter_ids_json=excluded.validated_adapter_ids_json
            """,
            (
                commit_sha,
                baseline_sha,
                run_id,
                run_url,
                artifact_sha256,
                json.dumps(sorted(adapter_ids), separators=(",", ":")),
            ),
        )
    return {
        "stored": True,
        "commit_sha": commit_sha,
        "workflow_run_id": run_id,
        "validated_adapter_count": 12,
        "validated_adapter_ids": sorted(adapter_ids),
        "runtime_commit_match": runtime_commit_sha() == commit_sha,
        "runtime_invocation_verified": False,
        "provider_calls": 0,
    }


def runtime_commit_sha() -> str | None:
    value = os.getenv("RENDER_GIT_COMMIT") or os.getenv("VERSAL_SOURCE_SHA")
    return value.lower() if _is_sha(value) else None


def current_ai6_ci_attestation() -> dict | None:
    commit_sha = runtime_commit_sha()
    if not commit_sha:
        return None
    init_ai6_ci_attestation_db()
    with connect() as db:
        row = db.execute(
            """
            SELECT commit_sha, baseline_sha, workflow_run_id, workflow_run_url,
                   artifact_sha256, validated_adapter_ids_json, created_at
            FROM ai6_ci_attestations
            WHERE commit_sha=?
            ORDER BY id DESC LIMIT 1
            """,
            (commit_sha,),
        ).fetchone()
    if not row:
        return None
    try:
        adapter_ids = json.loads(row["validated_adapter_ids_json"])
    except (TypeError, ValueError):
        return None
    if (
        not isinstance(adapter_ids, list)
        or len(adapter_ids) != 12
        or any(not isinstance(item, str) or not item for item in adapter_ids)
        or len(set(adapter_ids)) != 12
        or not _is_sha(row["baseline_sha"])
        or not isinstance(row["workflow_run_id"], int)
        or row["workflow_run_url"] != _REPO_RUN_PREFIX + str(row["workflow_run_id"])
        or not isinstance(row["artifact_sha256"], str)
        or not _DIGEST_RE.fullmatch(row["artifact_sha256"])
    ):
        return None
    return {
        "commit_sha": row["commit_sha"],
        "baseline_sha": row["baseline_sha"],
        "workflow_run_id": row["workflow_run_id"],
        "workflow_run_url": row["workflow_run_url"],
        "artifact_sha256": row["artifact_sha256"],
        "validated_adapter_ids": adapter_ids,
        "created_at": row["created_at"],
    }
