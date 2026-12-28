"""Account-scoped session validation for AI6 retrieval endpoints."""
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
    """Authenticate and validate all session identifiers present in or declared by a request."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(401, "Требуется авторизация VERSAL")
    if API_TOKEN and secrets.compare_digest(credentials.credentials, API_TOKEN):
        return {"type": "service"}
    principal = {"type": "user", **(await user_auth(credentials))}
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
        raise HTTPException(
            403,
            "Это действие доступно только служебной авторизации владельца",
        )
    route = request.scope.get("route")
    dependant = getattr(route, "dependant", None)
    query_required = path_required = body_required = False
    if dependant is not None:
        query_required = any(getattr(p, "name", None) == "session_id" for p in getattr(dependant, "query_params", []))
        path_required = any(getattr(p, "name", None) == "session_id" for p in getattr(dependant, "path_params", []))
        body_required = any(
            getattr(p, "name", None) == "session_id"
            or _model_has_session_field(getattr(p, "type_", None))
            for p in getattr(dependant, "body_params", [])
        )
    else:
        endpoint = getattr(route, "endpoint", None)
        try:
            parameters = inspect.signature(endpoint).parameters.values() if endpoint else ()
        except (TypeError, ValueError):
            parameters = ()
        for parameter in parameters:
            query_required = query_required or parameter.name == "session_id"
            body_required = body_required or parameter.name == "session_id" or _model_has_session_field(parameter.annotation)
    session_ids = []
    query_values = request.query_params.getlist("session_id")
    if query_required and not query_values:
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    if any(not isinstance(value, str) or not value for value in query_values):
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    session_ids.extend(query_values)
    path_value = request.path_params.get("session_id")
    if path_required and not path_value:
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    if path_value is not None:
        if not isinstance(path_value, str) or not path_value:
            raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
        session_ids.append(path_value)
    body_value = None
    if request.method in {"POST", "PUT", "PATCH"}:
        content_type = request.headers.get("content-type", "").lower()
        if "application/json" in content_type:
            try:
                body = await request.json()
            except Exception:
                body = None
            if isinstance(body, dict) and "session_id" in body:
                body_value = body.get("session_id")
        elif (
            "application/x-www-form-urlencoded" in content_type
            or "multipart/form-data" in content_type
        ):
            try:
                form = await request.form()
                form_values = form.getlist("session_id")
            except Exception:
                form_values = []
            if form_values:
                session_ids.extend(form_values)
    if body_required and body_value is None and not (
        "application/x-www-form-urlencoded" in request.headers.get("content-type", "").lower()
        or "multipart/form-data" in request.headers.get("content-type", "").lower()
    ):
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    if body_value is not None:
        if not isinstance(body_value, str) or not body_value:
            raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
        session_ids.append(body_value)
    if body_required and not session_ids:
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    if not session_ids or any(not verify_signed_session_id(value, principal.get("user_id", "")) for value in session_ids):
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")
    return principal

