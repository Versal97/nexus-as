#!/usr/bin/env python3
"""Read-only outbound VERSAL Companion connection to the hosted device API.

Only a fixed HTTPS status endpoint is reachable. The device token is read from
an environment variable, never from argv, a URL, or a log. No commands,
inventory upload, firmware operations, or synchronization are supported.
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_API_URL = "https://nexus-ai-api-5zcj.onrender.com"
ALLOWED_API_HOST = "nexus-ai-api-5zcj.onrender.com"
STATUS_PATH = "/v1/device-registry/agent/status"
TOKEN_ENV = "VERSAL_DEVICE_TOKEN"
REQUEST_TIMEOUT_SECONDS = 12
MAX_RESPONSE_BYTES = 64 * 1024


class CompanionConnectionError(RuntimeError):
    """A safe, user-displayable connection failure."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward a bearer credential to a redirect target.
        return None


def validate_api_url(value: str) -> str:
    parsed = urllib.parse.urlsplit(value.strip())
    if (
        parsed.scheme != "https"
        or parsed.hostname != ALLOWED_API_HOST
        or parsed.port is not None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Разрешён только официальный HTTPS API VERSAL.")
    return DEFAULT_API_URL


def build_status_request(api_url: str, token: str) -> urllib.request.Request:
    base = validate_api_url(api_url)
    if not token.startswith("vdev_") or len(token) < 40 or len(token) > 256:
        raise ValueError("Токен устройства отсутствует или имеет неверный формат.")
    return urllib.request.Request(
        base + STATUS_PATH,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "User-Agent": "VERSAL-Local-Companion/0.2.0",
        },
        method="GET",
    )


def fetch_status(api_url: str, token: str, timeout: int = REQUEST_TIMEOUT_SECONDS) -> dict[str, Any]:
    if not 1 <= timeout <= 15:
        raise ValueError("Тайм-аут должен быть от 1 до 15 секунд.")
    request = build_status_request(api_url, token)
    context = ssl.create_default_context()
    opener = urllib.request.build_opener(
        _NoRedirect,
        urllib.request.HTTPSHandler(context=context),
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 200:
                raise CompanionConnectionError("Облачный API вернул неожиданный статус.")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        # Do not include response bodies or request headers in diagnostics.
        if exc.code in (301, 302, 303, 307, 308):
            raise CompanionConnectionError("Перенаправления запрещены для запросов с токеном.") from None
        if exc.code in (401, 403):
            raise CompanionConnectionError("Токен устройства недействителен, истёк или отозван.") from None
        if exc.code == 404:
            raise CompanionConnectionError("Endpoint устройства не найден на сервере.") from None
        raise CompanionConnectionError("Не удалось выполнить запрос к облачному API (HTTP).") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CompanionConnectionError("Не удалось безопасно подключиться к облачному API VERSAL.") from None

    if len(raw) > MAX_RESPONSE_BYTES:
        raise CompanionConnectionError("Ответ облачного API превышает допустимый размер.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise CompanionConnectionError("Облачный API вернул некорректный JSON.") from None
    if not isinstance(payload, dict) or payload.get("status") != "active":
        raise CompanionConnectionError("Сервер не подтвердил активное сопряжение устройства.")
    # Return only the documented, non-secret status fields.
    capabilities = payload.get("capabilities", [])
    if not isinstance(capabilities, list) or any(item != "status" for item in capabilities):
        raise CompanionConnectionError("Сервер вернул неподдерживаемые разрешения устройства.")
    return {
        "service": "VERSAL Local Companion",
        "connection": "connected",
        "device_id": str(payload.get("device_id", "")),
        "status": "active",
        "capabilities": capabilities,
        "remote_commands": payload.get("remote_commands") is False,
        "firmware_write": payload.get("firmware_write") is False,
        "cloud_sync": payload.get("cloud_sync") is False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Проверить безопасное HTTPS-сопряжение VERSAL.")
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--timeout", type=int, default=REQUEST_TIMEOUT_SECONDS)
    args = parser.parse_args(argv)
    token = os.environ.get(TOKEN_ENV, "")
    if not token:
        parser.exit(2, f"Установи переменную окружения {TOKEN_ENV}; не передавай токен в аргументах.\n")
    try:
        result = fetch_status(args.api_url, token, args.timeout)
    except (ValueError, CompanionConnectionError) as exc:
        parser.exit(2, str(exc) + "\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
