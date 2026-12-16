#!/usr/bin/env python3
"""VERSAL Local Companion: loopback-only, read-only desktop companion.

Security properties:
- Binds exclusively to 127.0.0.1.
- Uses a randomly generated bearer token stored with owner-only permissions.
- Exposes only status and USB inventory GET endpoints.
- Does not execute commands, install software, write firmware, or accept remote hosts.
- Does not collect USB serial numbers.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from scripts.versal_device_bridge import enumerate_usb_devices

VERSION = "0.1.0"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DEFAULT_TOKEN_FILE = Path.home() / ".versal" / "local-companion.token"


def load_or_create_token(path: Path = DEFAULT_TOKEN_FILE) -> str:
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.is_symlink():
            raise RuntimeError("Token file must not be a symbolic link")
        mode = stat.S_IMODE(path.stat().st_mode)
        if os.name != "nt" and mode & 0o077:
            raise RuntimeError("Token file permissions are too broad; set them to 0600")
        token = path.read_text(encoding="utf-8").strip()
        if len(token) < 40:
            raise RuntimeError("Token file is invalid; remove it and restart to generate a new token")
        return token
    token = secrets.token_urlsafe(48)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(token + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return token


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class CompanionHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, server_address, token: str):
        if server_address[0] != DEFAULT_HOST:
            raise ValueError("VERSAL Local Companion may bind only to 127.0.0.1")
        self.token = token
        super().__init__(server_address, CompanionHandler)


class CompanionHandler(BaseHTTPRequestHandler):
    server: CompanionHTTPServer
    protocol_version = "HTTP/1.1"
    server_version = "VERSAL-Local-Companion"
    sys_version = ""

    def log_message(self, fmt, *args):
        # Avoid writing request headers or credentials to logs.
        return

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _authorized(self) -> bool:
        # Host validation mitigates DNS-rebinding attempts.
        host = self.headers.get("Host", "").lower()
        if host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
            self._send(403, {"error": "invalid_host"})
            return False
        header = self.headers.get("Authorization", "")
        scheme, _, supplied = header.partition(" ")
        if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, self.server.token):
            self._send(401, {"error": "unauthorized"})
            return False
        return True

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"service": "VERSAL Local Companion", "version": VERSION, "mode": "read_only"})
            return
        if self.path not in {"/v1/status", "/v1/devices"}:
            self._send(404, {"error": "not_found"})
            return
        if not self._authorized():
            return
        if self.path == "/v1/status":
            self._send(200, {
                "service": "VERSAL Local Companion",
                "version": VERSION,
                "status": "running",
                "host": "127.0.0.1",
                "mode": "read_only",
                "capabilities": ["status", "usb_inventory"],
                "firmware_write": False,
                "remote_control": False,
                "command_execution": False,
            })
            return
        try:
            devices = enumerate_usb_devices()
        except (OSError, ValueError, RuntimeError) as exc:
            self._send(503, {"error": "inventory_unavailable", "message": str(exc)[:240]})
            return
        self._send(200, {
            "mode": "read_only",
            "device_count": len(devices),
            "devices": devices[:100],
            "serial_numbers_collected": False,
            "firmware_write": False,
        })

    def do_POST(self):
        self._send(405, {"error": "method_not_allowed", "read_only": True})

    def do_PUT(self):
        self._send(405, {"error": "method_not_allowed", "read_only": True})

    def do_DELETE(self):
        self._send(405, {"error": "method_not_allowed", "read_only": True})


def create_server(token: str, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> CompanionHTTPServer:
    if host != DEFAULT_HOST:
        raise ValueError("Only 127.0.0.1 is supported; network-wide binding is disabled")
    if not 0 <= int(port) <= 65535:
        raise ValueError("Port must be between 0 and 65535")
    return CompanionHTTPServer((host, int(port)), token)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the read-only VERSAL Local Companion")
    parser.add_argument("--host", default=DEFAULT_HOST, help="fixed to 127.0.0.1 for security")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--token-file", type=Path, default=DEFAULT_TOKEN_FILE)
    args = parser.parse_args(argv)
    if not 1024 <= args.port <= 65535:
        parser.error("Port must be between 1024 and 65535")
    try:
        token = load_or_create_token(args.token_file)
        server = create_server(token, args.host, args.port)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"VERSAL Local Companion: {exc}\n")
    print("VERSAL Local Companion " + VERSION)
    print(f"Listening on http://127.0.0.1:{server.server_port}")
    print(f"Bearer token file: {args.token_file.expanduser()}")
    print("Read-only mode. Press Ctrl+C to stop.")
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nStopping VERSAL Local Companion.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
