"""Read-only Render API integration for VERSAL AI.

This module deliberately exposes metadata only. It never returns environment
variables, secret files, logs, or arbitrary upstream response bodies.
"""
import json
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer

from .config import RENDER_API_KEY

router = APIRouter(prefix="/v1/server-control/render", tags=["server-control"])

# Declare the Bearer scheme on this operation itself so Swagger UI attaches
# Authorization: Bearer <token> when executing the request. The router-level
# auth dependency in main.py remains responsible for validating the token.
swagger_bearer_scheme = HTTPBearer(auto_error=False)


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
        if exc.code == 429:
            raise HTTPException(503, "Render API временно ограничил частоту запросов.")
        raise HTTPException(502, "Render API вернул ошибку HTTP " + str(exc.code) + ".")
    except (urllib.error.URLError, TimeoutError):
        raise HTTPException(502, "Не удалось связаться с Render API.")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(502, "Render API вернул некорректный ответ.")


@router.get("/services", dependencies=[Depends(swagger_bearer_scheme)])
def list_render_services():
    """List basic service metadata; no mutations or secrets are exposed."""
    payload = _render_get("/v1/services?limit=100")
    if not isinstance(payload, list):
        raise HTTPException(502, "Неожиданный формат ответа Render API.")
    items = []
    for entry in payload:
        service = entry.get("service", entry) if isinstance(entry, dict) else {}
        if not isinstance(service, dict):
            continue
        items.append({
            "id": service.get("id"),
            "name": service.get("name"),
            "type": service.get("type"),
            "created_at": service.get("createdAt"),
            "updated_at": service.get("updatedAt"),
            "suspended": service.get("suspended"),
        })
    return {"provider": "render", "read_only": True, "count": len(items), "items": items}
