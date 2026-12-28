"""Additional account/session ownership guard for routes with multiple session sources.

The legacy shared auth dependency validates one session_id. This dependency
validates every session_id declared by a route (query, path, and JSON body)
without modifying the protected central security module.
"""
from __future__ import annotations

import inspect
import secrets
from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials

from .security import API_TOKEN, bearer_scheme, user_auth, verify_signed_session_id


def _model_has_session_field(model_type) -> bool:
    fields = getattr(model_type, "model_fields", None) or getattr(model_type, "__fields__", {})
    return "session_id" in fields


async def account_session_auth(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """Authenticate and verify every declared session source belongs to the account."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(401, "Требуется авторизация VERSAL")

    if API_TOKEN and secrets.compare_digest(credentials.credentials, API_TOKEN):
        return {"type": "service"}

    principal = await user_auth(credentials)
    service_only_paths = (
        "/v1/admin/",
        "/v1/server-control/render",
        "/v1/learning/run-due",
        "/v1/evolution/global",
        "/v1/evolution/experiments",
    )
    if any(
        request.url.path == path or request.url.path.startswith(path)
        for path in service_only_paths
    ):
        raise HTTPException(403, "Это действие доступно только служебной авторизации владельца")

    route = request.scope.get("route")
    dependant = getattr(route, "dependant", None)
    query_required = False
    path_required = False
    body_required = False

    if dependant is not None:
        query_required = any([
            getattr(parameter, "name", None) == "session_id"
            for parameter in getattr(dependant, "query_params", [])
        ])
        path_required = any([
            getattr(parameter, "name", None) == "session_id"
            for parameter in getattr(dependant, "path_params", [])
        ])
        body_required = any([
            _model_has_session_field(getattr(parameter, "type_", None))
            for parameter in getattr(dependant, "body_params", [])
        ])
    else:
        endpoint = getattr(route, "endpoint", None)
        try:
            parameters = inspect.signature(endpoint).parameters.values() if endpoint else ()
        except (TypeError, ValueError):
            parameters = ()
        for parameter in parameters:
            if parameter.name == "session_id":
                query_required = True
            if _model_has_session_field(parameter.annotation):
                body_required = True

    session_ids: list[str] = []
    if query_required:
        values = request.query_params.getlist("session_id")
        if not values or any(not isinstance(value, str) or not value for value in values):
            raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
        session_ids.extend(values)
    if path_required:
        value = request.path_params.get("session_id")
        if not isinstance(value, str) or not value:
            raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
        session_ids.append(value)
    body_value = None
    if request.method in {"POST", "PUT", "PATCH"}:
        try:
            body = await request.json()
        except Exception:
            body = None
        if isinstance(body, dict) and "session_id" in body:
            body_value = body.get("session_id")
    if body_required or body_value is not None:
        if not isinstance(body_value, str) or not body_value:
            raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
        session_ids.append(body_value)

    if not session_ids or any(
        not verify_signed_session_id(value, principal.get("user_id", ""))
        for value in session_ids
    ):
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    return principal

