"""Read-only GitHub Actions evidence for the public VERSAL repository."""
import json
import os
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends

from .security import auth

router = APIRouter(prefix="/v1/evolution/ci", tags=["evolution-ci"])
DEFAULT_REPOSITORY = "Versal97/nexus-as"
WORKFLOW_NAME = "VERSAL AI checks"


def fetch_ci_status():
    """Fetch the latest main-branch CI run without requiring a GitHub secret.

    The repository is public. A missing network response is reported as unavailable;
    it is never converted into a successful test result.
    """
    repository = os.getenv("VERSAL_GITHUB_REPOSITORY", DEFAULT_REPOSITORY).strip()
    url = f"https://api.github.com/repos/{repository}/actions/runs?branch=main&per_page=30"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "VERSAL-AI-CI-Evidence",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=6) as response:
            payload = json.loads(response.read().decode("utf-8"))
        runs = [
            item for item in payload.get("workflow_runs", [])
            if item.get("name") == WORKFLOW_NAME and item.get("head_branch") == "main"
        ]
        runs.sort(key=lambda item: item.get("created_at") or "", reverse=True)
        latest = runs[0] if runs else None
        successful = next(
            (item for item in runs if item.get("status") == "completed" and item.get("conclusion") == "success"),
            None,
        )
        def compact(item):
            if not item:
                return None
            return {
                "id": item.get("id"),
                "run_number": item.get("run_number"),
                "status": item.get("status"),
                "conclusion": item.get("conclusion"),
                "head_sha": item.get("head_sha"),
                "created_at": item.get("created_at"),
                "updated_at": item.get("updated_at"),
                "html_url": item.get("html_url"),
            }
        return {
            "state": "available",
            "repository": repository,
            "workflow": WORKFLOW_NAME,
            "latest_run": compact(latest),
            "last_successful_run": compact(successful),
            "runs_checked": len(runs),
            "message": None if runs else "Запуски этого workflow в ветке main пока не найдены.",
        }
    except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
        return {
            "state": "unavailable",
            "repository": repository,
            "workflow": WORKFLOW_NAME,
            "latest_run": None,
            "last_successful_run": None,
            "runs_checked": 0,
            "message": f"GitHub Actions недоступен: {type(exc).__name__}.",
        }


@router.get("/status", dependencies=[Depends(auth)])
def ci_status():
    return fetch_ci_status()
