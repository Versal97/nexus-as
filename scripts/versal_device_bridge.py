#!/usr/bin/env python3
"""Read-only local USB inventory for VERSAL Device Bridge.

This utility only lists USB devices exposed by the host operating system.
It does not install software, alter firmware, unlock bootloaders, or transmit
commands to connected devices.
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
from pathlib import Path


def _linux_devices(root: Path = Path("/sys/bus/usb/devices")) -> list[dict]:
    devices = []
    if not root.exists():
        return devices
    for entry in sorted(root.iterdir()):
        vendor = entry / "idVendor"
        product_id = entry / "idProduct"
        if not vendor.is_file() or not product_id.is_file():
            continue
        def read_optional(name: str) -> str | None:
            try:
                return (entry / name).read_text(encoding="utf-8").strip() or None
            except OSError:
                return None
        devices.append({
            "name": read_optional("product") or entry.name,
            "manufacturer": read_optional("manufacturer"),
            "vendor_id": read_optional("idVendor"),
            "product_id": read_optional("idProduct"),
            "bus_number": read_optional("busnum"),
            "device_number": read_optional("devnum"),
        })
    return devices


def _windows_devices() -> list[dict]:
    command = (
        "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\\*' } "
        "| Select-Object -First 100 Class,FriendlyName,Status "
        "| ConvertTo-Json -Compress"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True, text=True, timeout=12, check=True,
    )
    if not result.stdout.strip():
        return []
    payload = json.loads(result.stdout)
    rows = payload if isinstance(payload, list) else [payload]
    return [{
        "name": row.get("FriendlyName") or "USB device",
        "category": row.get("Class"),
        "status": row.get("Status"),
    } for row in rows]


def _macos_devices() -> list[dict]:
    result = subprocess.run(
        ["system_profiler", "SPUSBDataType", "-json"],
        capture_output=True, text=True, timeout=15, check=True,
    )
    payload = json.loads(result.stdout)
    devices = []

    def visit(items):
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            if "_name" in item:
                devices.append({
                    "name": item.get("_name"),
                    "manufacturer": item.get("manufacturer"),
                    "vendor_id": item.get("vendor_id"),
                    "product_id": item.get("product_id"),
                })
            visit(item.get("_items", []))

    visit(payload.get("SPUSBDataType", []))
    return devices


def enumerate_usb_devices(system: str | None = None, linux_root: Path = Path("/sys/bus/usb/devices")) -> list[dict]:
    current = (system or platform.system()).casefold()
    if current == "linux":
        return _linux_devices(linux_root)
    if current == "windows":
        if not shutil.which("powershell"):
            raise RuntimeError("PowerShell is unavailable")
        return _windows_devices()
    if current == "darwin":
        if not shutil.which("system_profiler"):
            raise RuntimeError("system_profiler is unavailable")
        return _macos_devices()
    raise RuntimeError("Unsupported host operating system: " + current)


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only VERSAL USB inventory")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args()
    try:
        devices = enumerate_usb_devices()
        result = {
            "bridge": "VERSAL Device Bridge",
            "version": "0.1.0",
            "mode": "read_only",
            "host": platform.system(),
            "device_count": len(devices),
            "devices": devices,
            "firmware_write": False,
            "software_install": False,
        }
        print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError, RuntimeError) as exc:
        print(json.dumps({"mode": "read_only", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
