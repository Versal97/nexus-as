"""Read-only Render API integration for VERSAL AI.

Only bounded metadata is exposed. This module never returns environment
variables, secret files, arbitrary upstream response bodies, or mutates services.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from fastapi import APIRouter, Depends, HTTPException, Query

from .security import auth
from .config import RENDER_API_KEY

router = APIRouter(
    prefix="/v1/server-control/render",
    tags=["server-control"],
    dependencies=[Depends(auth)],
)

_SERVICE_ID = re.compile(r"^srv-[a-z0-9]{20}$")


def _service_path(service_id: str) -> str:
    if not _SERVICE_ID.fullmatch(service_id):
        raise HTTPException(400, "Некорректный ID сервиса Render.")
    return urllib.parse.quote(service_id, safe="")


def _render_get(path: str):
    if not RENDER_API_KEY:
        raise HTTPException(503, "На Render не настроен RENDER_API_KEY.")
    request = urllib.request.Request(
        "https://api.render.com" + path,
        method="GET",
        headers={
            "Accept": "application/json",
            "Authorization": "Bearer " + RENDER_API_KEY,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(502, "Render API отклонил ключ или у ключа недостаточно прав.")
        if exc.code == 404:
            raise HTTPException(404, "Сервис или ресурс Render не найден.")
        if exc.code == 429:
            raise HTTPException(503, "Render API временно ограничил частоту запросов.")
        raise HTTPException(502, "Render API вернул ошибку HTTP " + str(exc.code) + ".")
    except (urllib.error.URLError, TimeoutError):
        raise HTTPException(502, "Не удалось связаться с Render API.")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(502, "Render API вернул некорректный ответ.")


def _list_payload(payload, key=None):
    if not isinstance(payload, list):
        raise HTTPException(502, "Неожиданный формат ответа Render API.")
    items = []
    for entry in payload:
        item = entry.get(key, entry) if isinstance(entry, dict) and key else entry
        if isinstance(item, dict):
            items.append(item)
    return items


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
            "suspended": service.get("suspended"),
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
