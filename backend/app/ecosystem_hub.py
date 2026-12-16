"""Unified, evidence-based VERSAL ecosystem overview."""
from fastapi import APIRouter, Depends
from .security import auth

router = APIRouter(prefix="/v1/ecosystem", tags=["ecosystem"], dependencies=[Depends(auth)])

PLATFORM_MATRIX = [
    {"id": "web", "status": "available", "integration": "PWA", "notes": "Works in a supported browser; device access is browser-limited."},
    {"id": "windows", "status": "partial", "integration": "Local Companion + outbound status agent", "notes": "Read-only local USB inventory; optional outbound HTTPS device-status heartbeat."},
    {"id": "macos", "status": "partial", "integration": "Local Companion + outbound status agent", "notes": "Read-only local USB inventory; optional outbound HTTPS device-status heartbeat."},
    {"id": "linux", "status": "partial", "integration": "Local Companion + outbound status agent", "notes": "Read-only local USB inventory; optional outbound HTTPS device-status heartbeat."},
    {"id": "android", "status": "planned", "integration": "Native Android app", "notes": "Requires a signed app and explicit USB/ADB consent."},
    {"id": "ios", "status": "partial", "integration": "PWA / native app", "notes": "PWA is available; persistent background USB agent is not supported by the web app."},
    {"id": "watchos", "status": "planned", "integration": "Paired watch app", "notes": "Must use Apple's supported app and pairing model."},
    {"id": "tvos", "status": "planned", "integration": "tvOS app", "notes": "Must use Apple's supported app model; no arbitrary USB installation."},
    {"id": "android_tv", "status": "planned", "integration": "Android TV app", "notes": "Depends on model, vendor APIs and user approval."},
    {"id": "webos", "status": "planned", "integration": "webOS app", "notes": "Depends on LG developer platform and model support."},
    {"id": "tizen", "status": "planned", "integration": "Tizen app", "notes": "Depends on Samsung developer platform and model support."},
]


def build_ecosystem_status(capability_registry: dict, api_version: str) -> dict:
    items = capability_registry.get("items", [])
    counts = {"available": 0, "partial": 0, "planned": 0, "blocked": 0}
    for item in items:
        status = item.get("status", "planned")
        counts[status if status in counts else "planned"] += 1
    return {
        "name": "VERSAL AI",
        "ecosystem_version": "1.1.0",
        "api_version": api_version,
        "mode": "integrated_control_plane",
        "capabilities": {"counts": counts, "items": items},
        "platforms": PLATFORM_MATRIX,
        "security": {
            "human_approval_required_for_external_actions": True,
            "automatic_firmware_flashing": False,
            "arbitrary_remote_command_execution": False,
            "unreviewed_self_modification": False,
            "local_companion_cloud_pairing": "approval_gated_status_only",
        },
        "known_gaps": [
            "Signed installers for desktop operating systems",
            "Native OS credential-store integration for device tokens",
            "Authenticated USB-inventory transfer with explicit consent",
            "Native Android, watch and TV applications",
            "Cross-device synchronization and conflict resolution",
            "Operational monitoring and end-to-end deployment verification",
        ],
    }


@router.get("/status")
def ecosystem_status():
    # Lazy import avoids coupling this router to application startup.
    from .main import app, client, fetch_ci_status, build_capability_registry
    registry = build_capability_registry(
        app.openapi().get("paths", {}).keys(),
        ci_status=fetch_ci_status(),
        provider_configured=client is not None,
    )
    return build_ecosystem_status(registry, app.version)
