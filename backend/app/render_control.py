"""Render API integration for VERSAL AI.

Read operations use a read-only credential. Mutating operations require a
separate write credential and an explicit, action-specific confirmation.
Only bounded metadata is returned; secrets and arbitrary upstream payloads
are never exposed.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from .security import auth
from .config import RENDER_API_KEY, RENDER_WRITE_API_KEY

router = APIRouter(
    prefix="/v1/server-control/render",
    tags=["server-control"],
    dependencies=[Depends(auth)],
)

_SERVICE_ID = re.compile(r"^srv-[a-z0-9]{20}$")


class RestartRequest(BaseModel):
    confirm: Literal["RESTART"]


class DeployRequest(BaseModel):
    confirm: Literal["DEPLOY"]
    clear_cache: bool = False


def _service_path(service_id: str) -> str:
    if not _SERVICE_ID.fullmatch(service_id):
        raise HTTPException(400, "Некорректный ID сервиса Render.")
    return urllib.parse.quote(service_id, safe="")


def _render_request(method: str, path: str, api_key: str, payload=None):
    if not api_key:
        raise HTTPException(503, "Для этой операции не настроен соответствующий ключ Render.")
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {
        "Accept": "application/json",
        "Authorization": "Bearer " + api_key,
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        "https://api.render.com" + path,
        data=body,
        method=method,
        headers=headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(502, "Render API отклонил ключ или у него недостаточно прав.")
        if exc.code == 404:
            raise HTTPException(404, "Сервис или ресурс Render не найден.")
        if exc.code == 429:
            raise HTTPException(503, "Render API временно ограничил частоту запросов.")
        raise HTTPException(502, "Render API вернул ошибку HTTP " + str(exc.code) + ".")
    except (urllib.error.URLError, TimeoutError):
        raise HTTPException(502, "Не удалось связаться с Render API.")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(502, "Render API вернул некорректный ответ.")


def _render_get(path: str):
    return _render_request("GET", path, RENDER_API_KEY)


def _render_post(path: str, payload=None):
    return _render_request("POST", path, RENDER_WRITE_API_KEY, payload)


def _list_payload(payload, key=None):
    if not isinstance(payload, list):
        raise HTTPException(502, "Неожиданный формат ответа Render API.")
    items = []
    for entry in payload:
        item = entry.get(key, entry) if isinstance(entry, dict) and key else entry
        if isinstance(item, dict):
            items.append(item)
    return items


def _action_summary(payload, key=None):
    item = payload.get(key, payload) if isinstance(payload, dict) and key else payload
    if not isinstance(item, dict):
        item = {}
    return {
        "id": item.get("id"),
        "status": item.get("status"),
        "created_at": item.get("createdAt"),
        "updated_at": item.get("updatedAt"),
    }


@router.get("/services")
def list_render_services():
    """List basic service metadata."""
    payload = _render_get("/v1/services?limit=100")
    items = []
    for service in _list_payload(payload, "service"):
        items.append({
            "id": service.get("id"),
            "name": service.get("name"),
            "type": service.get("type"),
            "created_at": service.get("createdAt"),
            "updated_at": service.get("updatedAt"),
            # Render returns suspended as an enum string on current API versions.
            # Only the exact "suspended" state means the service is paused;
            # strings such as "not_suspended" must never be treated as truthy booleans.
            "state": (
                service.get("suspended")
                if service.get("suspended") in ("suspended", "not_suspended", "suspending", "resuming")
                else ("suspended" if service.get("suspended") is True else "not_suspended" if service.get("suspended") is False else "unknown")
            ),
            "suspended": service.get("suspended") is True or service.get("suspended") == "suspended",
        })
    return {"provider": "render", "read_only": True, "count": len(items), "items": items}


@router.get("/services/{service_id}/deploys")
def list_service_deploys(
    service_id: str,
    limit: int = Query(default=10, ge=1, le=50),
):
    """List recent deployments for one service."""
    sid = _service_path(service_id)
    payload = _render_get(f"/v1/services/{sid}/deploys?limit={limit}")
    items = []
    for deploy in _list_payload(payload, "deploy"):
        commit = deploy.get("commit") if isinstance(deploy.get("commit"), dict) else {}
        items.append({
            "id": deploy.get("id"),
            "status": deploy.get("status"),
            "trigger": deploy.get("trigger"),
            "commit_id": commit.get("id"),
            "commit_message": commit.get("message"),
            "created_at": deploy.get("createdAt"),
            "updated_at": deploy.get("updatedAt"),
            "started_at": deploy.get("startedAt"),
            "finished_at": deploy.get("finishedAt"),
        })
    return {"provider": "render", "read_only": True, "service_id": service_id, "count": len(items), "items": items}


@router.get("/services/{service_id}/events")
def list_service_events(
    service_id: str,
    limit: int = Query(default=20, ge=1, le=50),
):
    """List recent lifecycle events for one service."""
    sid = _service_path(service_id)
    payload = _render_get(f"/v1/services/{sid}/events?limit={limit}")
    items = []
    for event in _list_payload(payload, "event"):
        items.append({
            "id": event.get("id"),
            "timestamp": event.get("timestamp"),
            "service_id": event.get("serviceId"),
            "type": event.get("type"),
            "details": event.get("details"),
        })
    return {"provider": "render", "read_only": True, "service_id": service_id, "count": len(items), "items": items}


@router.get("/services/{service_id}/instances")
def list_service_instances(service_id: str):
    """List runtime instance status without exposing network or secret data."""
    sid = _service_path(service_id)
    payload = _render_get(f"/v1/services/{sid}/instances")
    items = []
    for instance in _list_payload(payload, "instance"):
        items.append({
            "id": instance.get("id"),
            "status": instance.get("status"),
            "region": instance.get("region"),
            "created_at": instance.get("createdAt"),
            "updated_at": instance.get("updatedAt"),
        })
    return {"provider": "render", "read_only": True, "service_id": service_id, "count": len(items), "items": items}


@router.post("/services/{service_id}/restart")
def restart_service(service_id: str, request: RestartRequest):
    """Restart one service. Requires a separate write key and explicit confirmation."""
    sid = _service_path(service_id)
    payload = _render_post(f"/v1/services/{sid}/restart")
    return {
        "provider": "render",
        "action": "restart",
        "service_id": service_id,
        "accepted": True,
        "result": _action_summary(payload, "deploy"),
    }


@router.post("/services/{service_id}/deploy")
def trigger_service_deploy(service_id: str, request: DeployRequest):
    """Trigger the latest connected commit. Cache clearing is opt-in."""
    sid = _service_path(service_id)
    payload = _render_post(
        f"/v1/services/{sid}/deploys",
        {"clearCache": "clear" if request.clear_cache else "do_not_clear"},
    )
    return {
        "provider": "render",
        "action": "deploy",
        "service_id": service_id,
        "accepted": True,
        "result": _action_summary(payload, "deploy"),
    }
