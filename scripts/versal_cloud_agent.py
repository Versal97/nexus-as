#!/usr/bin/env python3
"""VERSAL outbound device-status agent.

Makes HTTPS-only, read-only status requests using an owner-approved device token.
It never accepts inbound connections, executes remote commands, or writes firmware.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

DEFAULT_TOKEN_FILE = Path.home() / ".versal" / "device-token"
MIN_INTERVAL_SECONDS = 60
MAX_INTERVAL_SECONDS = 24 * 60 * 60
REQUEST_TIMEOUT_SECONDS = 15


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse redirects so bearer credentials cannot be forwarded elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_api_url(api_url: str) -> str:
    parsed = urlsplit(api_url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("API URL must use HTTPS and include a hostname")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("API URL must not contain credentials, query, or fragment")
    if parsed.path not in ("", "/"):
        raise ValueError("Pass the API origin only, without an endpoint path")
    return f"https://{parsed.netloc}"


def load_device_token(path: Path = DEFAULT_TOKEN_FILE) -> str:
    path = path.expanduser()
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Device token file is missing or is a symbolic link")
    mode = stat.S_IMODE(path.stat().st_mode)
    if os.name != "nt" and mode & 0o077:
        raise RuntimeError("Device token file permissions must be 0600")
    token = path.read_text(encoding="utf-8").strip()
    if not token.startswith("vdev_") or len(token) < 40:
        raise RuntimeError("Device token is invalid")
    return token


def fetch_device_status(api_url: str, token: str, opener: Any = None) -> dict:
    origin = validate_api_url(api_url)
    if not token.startswith("vdev_") or len(token) < 40:
        raise ValueError("A valid owner-approved device token is required")
    request = urllib.request.Request(
        origin + "/v1/device-registry/agent/status",
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "User-Agent": "VERSAL-Device-Agent/0.1",
        },
        method="GET",
    )
    client = opener or urllib.request.build_opener(NoRedirectHandler())
    try:
        with client.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise RuntimeError(f"VERSAL API returned HTTP {response.status}")
            raw = response.read(16_384)
    except urllib.error.HTTPError as exc:
        # Do not include response bodies or request headers in logs.
        raise RuntimeError(f"VERSAL API rejected the status check (HTTP {exc.code})") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"VERSAL API connection failed: {exc.reason}") from None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("VERSAL API returned an invalid status response") from None
    if not isinstance(payload, dict) or payload.get("status") != "active":
        raise RuntimeError("Device is not active in VERSAL")
    return {
        "device_id": str(payload.get("device_id", "")),
        "status": "active",
        "capabilities": payload.get("capabilities", []),
        "remote_commands": bool(payload.get("remote_commands", False)),
        "firmware_write": bool(payload.get("firmware_write", False)),
        "cloud_sync": bool(payload.get("cloud_sync", False)),
    }


def run(api_url: str, token_file: Path, interval: int, once: bool = False) -> int:
    if not MIN_INTERVAL_SECONDS <= interval <= MAX_INTERVAL_SECONDS:
        raise ValueError("Interval must be between 60 and 86400 seconds")
    token = load_device_token(token_file)
    while True:
        try:
            status = fetch_device_status(api_url, token)
            print(json.dumps(status, ensure_ascii=False))
        except (RuntimeError, ValueError) as exc:
            print(f"VERSAL device status unavailable: {exc}")
        if once:
            return 0
        time.sleep(interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the read-only VERSAL outbound device agent")
    parser.add_argument("--api-url", required=True, help="HTTPS VERSAL API origin")
    parser.add_argument("--device-token-file", type=Path, default=DEFAULT_TOKEN_FILE)
    parser.add_argument("--interval", type=int, default=300, help="status interval in seconds (60–86400)")
    parser.add_argument("--once", action="store_true", help="perform one status check and exit")
    args = parser.parse_args(argv)
    try:
        validate_api_url(args.api_url)
        return run(args.api_url, args.device_token_file, args.interval, args.once)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"VERSAL device agent: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
