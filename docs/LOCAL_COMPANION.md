# VERSAL Local Companion

A lightweight, cross-platform desktop companion foundation for Windows, macOS and Linux. It is intentionally read-only in this release.

## Requirements

- Python 3.10 or newer
- No third-party Python packages
- USB inventory depends on the host OS facilities described in `UNIVERSAL_DEVICE_FABRIC.md`

## Start

From the repository root:

```bash
python scripts/versal_local_companion.py
```

The service binds only to `127.0.0.1:8765`. On first launch it creates a random bearer token at `~/.versal/local-companion.token` (owner-only file permissions on POSIX). Keep this token private.

## Read the local status

```bash
TOKEN="$(cat ~/.versal/local-companion.token)"
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8765/v1/status
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8765/v1/devices
```

Windows PowerShell:

```powershell
$token = Get-Content "$HOME\.versal\local-companion.token" -Raw
Invoke-RestMethod -Headers @{ Authorization = "Bearer $($token.Trim())" } http://127.0.0.1:8765/v1/status
```

## API

- `GET /health`: minimal health response, no sensitive details.
- `GET /v1/status`: authenticated status and fixed capability flags.
- `GET /v1/devices`: authenticated, read-only USB inventory.
- All other routes are unavailable. POST/PUT/DELETE return 405.

## Security model

- Loopback-only binding; attempts to bind to `0.0.0.0` or another host fail.
- Bearer authentication uses constant-time comparison.
- Host header allowlist mitigates DNS-rebinding attacks.
- No CORS headers are sent.
- Token is generated with the OS cryptographic random source and stored with 0600 permissions on POSIX.
- No serial numbers are collected.
- No arbitrary command execution, firmware writing, bootloader unlocking, remote shell, or software installation.
- Stop with Ctrl+C. Do not expose this port through a router, reverse proxy, or tunnel.

## Optional user startup

Linux (systemd user service): create `~/.config/systemd/user/versal-local-companion.service`:

```ini
[Unit]
Description=VERSAL Local Companion
After=network.target

[Service]
Type=simple
WorkingDirectory=%h/nexus-as
ExecStart=/usr/bin/python3 %h/nexus-as/scripts/versal_local_companion.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=read-only

[Install]
WantedBy=default.target
```

Then run `systemctl --user daemon-reload` and `systemctl --user enable --now versal-local-companion.service`. Adjust `WorkingDirectory` and `ExecStart` to the actual clone path.

For macOS, use a user LaunchAgent only after reviewing the plist and replacing the repository path. On Windows, use Task Scheduler with the current user's account and the same Python command. Automatic startup is optional and is not enabled by this repository.

## Current limitations

This companion does not yet authenticate to or synchronize with the hosted VERSAL API. It does not install itself automatically, control connected devices, or run as a privileged system service. The next step is a reviewed, signed installer and an explicit, per-device permission model.
