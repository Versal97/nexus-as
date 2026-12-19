"""Guarded publishing of approved VERSAL patches to a GitHub draft PR."""
import base64
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .config import VERSAL_GITHUB_TOKEN, VERSAL_GITHUB_REPOSITORY, VERSAL_GITHUB_BASE_BRANCH
from .db import connect
from .security import auth

router = APIRouter(prefix="/v1/skills", tags=["skills"])

class ApplyPatchIn(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    confirm: Literal[True]

def github_request(method: str, path: str, payload=None):
    if not VERSAL_GITHUB_TOKEN or not VERSAL_GITHUB_REPOSITORY:
        raise HTTPException(503, "GitHub-интеграция не настроена на сервере.")
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        "https://api.github.com" + path,
        data=data,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + VERSAL_GITHUB_TOKEN,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "VERSAL-AI-Patch-Workflow",
            **({"Content-Type": "application/json"} if data is not None else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read(2_000_000)
            return json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise HTTPException(409, "Файл или ветка не найдены в GitHub.") from exc
        if exc.code in (409, 422):
            raise HTTPException(409, "GitHub отклонил операцию из-за конфликта.") from exc
        if exc.code in (401, 403):
            raise HTTPException(502, "GitHub не разрешил операцию. Проверьте права интеграции.") from exc
        raise HTTPException(502, "Ошибка GitHub API: HTTP " + str(exc.code)) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise HTTPException(502, "Не удалось связаться с GitHub.") from exc

@router.post("/patch-proposals/{proposal_id}/apply", dependencies=[Depends(auth)])
def apply_approved_patch(proposal_id: str, body: ApplyPatchIn):
    """Create a new branch and draft PR; never write to the base branch."""
    if not VERSAL_GITHUB_TOKEN or not VERSAL_GITHUB_REPOSITORY:
        raise HTTPException(503, "GitHub-интеграция не настроена на сервере.")
    repo = VERSAL_GITHUB_REPOSITORY
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise HTTPException(503, "Некорректно настроен репозиторий GitHub.")
    with connect() as db:
        row = db.execute(
            "SELECT * FROM code_patch_proposals WHERE id = ? AND session_id = ?",
            (proposal_id, body.session_id),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Заявка не найдена.")
    if row["status"] != "approved":
        raise HTTPException(409, "Сначала необходимо отдельно одобрить заявку.")
    if row["validation_status"] != "passed":
        raise HTTPException(409, "Перед публикацией требуется успешная статическая проверка заявки.")
    if row["application_pr_url"]:
        return {
            "status": "already_published",
            "branch": row["application_branch"],
            "pull_request_url": row["application_pr_url"],
            "base_branch_modified": False,
        }
    if not row["proposed_source"]:
        raise HTTPException(409, "В заявке нет сохранённого текста исправления. Создайте новую заявку.")
    proposed_hash = hashlib.sha256(row["proposed_source"].encode("utf-8")).hexdigest()
    if proposed_hash != row["proposed_sha256"]:
        raise HTTPException(409, "Сохранённый текст исправления не совпадает с контрольной суммой заявки.")
    base_branch = VERSAL_GITHUB_BASE_BRANCH
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", base_branch) or ".." in base_branch:
        raise HTTPException(503, "Некорректно настроено имя основной ветки GitHub.")
    encoded_path = urllib.parse.quote(row["file_path"], safe="/")
    encoded_base = urllib.parse.quote(base_branch, safe="")
    current = github_request("GET", f"/repos/{repo}/contents/{encoded_path}?ref={encoded_base}")
    if current.get("type") != "file" or current.get("encoding") != "base64":
        raise HTTPException(409, "GitHub не вернул обычный текстовый файл.")
    try:
        current_source = base64.b64decode(current["content"], validate=False).decode("utf-8")
    except (KeyError, ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(409, "Не удалось проверить исходный файл GitHub.") from exc
    current_hash = hashlib.sha256(current_source.encode("utf-8")).hexdigest()
    if current_hash != row["base_sha256"]:
        raise HTTPException(409, "Исходный файл изменился после создания заявки. Нужен новый анализ и новый diff.")
    base_ref = github_request("GET", f"/repos/{repo}/git/ref/heads/{encoded_base}")
    base_sha = base_ref.get("object", {}).get("sha")
    if not base_sha:
        raise HTTPException(502, "GitHub не вернул SHA основной ветки.")
    safe_id = proposal_id.replace("-", "")[:16]
    new_branch = f"versal/patch-{safe_id}"
    github_request("POST", f"/repos/{repo}/git/refs", {
        "ref": "refs/heads/" + new_branch,
        "sha": base_sha,
    })
    content_b64 = base64.b64encode(row["proposed_source"].encode("utf-8")).decode("ascii")
    github_request("PUT", f"/repos/{repo}/contents/{encoded_path}", {
        "message": f"VERSAL: propose reviewed patch {safe_id}",
        "content": content_b64,
        "sha": current.get("sha"),
        "branch": new_branch,
    })
    pr = github_request("POST", f"/repos/{repo}/pulls", {
        "title": f"VERSAL patch proposal: {row['file_path']}",
        "head": new_branch,
        "base": base_branch,
        "draft": True,
        "body": (
            "Automated patch proposal from VERSAL AI.\n\n"
            f"Proposal: {proposal_id}\n"
            f"File: {row['file_path']}\n"
            f"Base SHA-256 verified before branch creation: {current_hash}\n\n"
            "This is a draft PR. Review and CI are required before merging. "
            "The base branch was not modified by the VERSAL workflow."
        ),
    })
    pr_url = pr.get("html_url")
    if not pr_url:
        raise HTTPException(502, "GitHub создал ветку, но не вернул ссылку на Pull Request.")
    with connect() as db:
        db.execute(
            "UPDATE code_patch_proposals SET application_branch = ?, application_pr_url = ?, "
            "applied_at = CURRENT_TIMESTAMP WHERE id = ? AND session_id = ? AND application_pr_url = ''",
            (new_branch, pr_url, proposal_id, body.session_id),
        )
    return {
        "status": "draft_pull_request_created",
        "branch": new_branch,
        "pull_request_url": pr_url,
        "base_branch_modified": False,
        "merge_performed": False,
        "ci_required_before_merge": True,
    }
