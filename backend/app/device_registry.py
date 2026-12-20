"""Account-owned device pairing with one-time codes and scoped device credentials.

The registry does not execute remote commands or control hardware. A device is
pending until its owner explicitly approves it; credentials are shown only once.
"""
import hashlib
import json
import secrets
import time
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .db import connect
from .security import user_auth

router = APIRouter(prefix="/v1/device-registry", tags=["device-registry"])
device_bearer = HTTPBearer(auto_error=False)
PAIRING_TTL_SECONDS = 10 * 60
DEVICE_TOKEN_TTL_SECONDS = 30 * 24 * 60 * 60
DEVICE_TOKEN_PREFIX = "vdev_"
SUPPORTED_CAPABILITIES = {"status"}
SUPPORTED_PLATFORMS = (
    "windows", "macos", "linux", "android", "ios", "ipados",
    "watchos", "tvos", "android_tv", "webos", "tizen", "unknown",
)


class PairingCreateIn(BaseModel):
    label: str = Field(default="Новое устройство", min_length=1, max_length=80)


class PairingClaimIn(BaseModel):
    pairing_code: str = Field(min_length=32, max_length=128)
    device_label: str = Field(min_length=1, max_length=80)
    platform: Literal[
        "windows", "macos", "linux", "android", "ios", "ipados",
        "watchos", "tvos", "android_tv", "webos", "tizen", "unknown",
    ]
    requested_capabilities: list[Literal["status"]] = Field(
        default_factory=lambda: ["status"], max_length=1
    )


class DeviceApprovalIn(BaseModel):
    granted_capabilities: list[Literal["status"]] = Field(
        default_factory=lambda: ["status"], max_length=1
    )


def _owner_id(principal: dict) -> str:
    # user_auth returns an account principal with user_id but no synthetic type field.
    # Service principals have no user_id and are rejected here.
    if not principal.get("user_id"):
        raise HTTPException(403, "Сопряжение устройств доступно только из аккаунта VERSAL")
    return str(principal["user_id"])


def _decode_capabilities(value: object) -> list[str]:
    """Decode persisted capability JSON fail-closed.

    Corrupt, non-list, or unknown values never grant a capability.
    """
    try:
        decoded = json.loads(value) if isinstance(value, str) else None
    except (TypeError, ValueError):
        return []
    if not isinstance(decoded, list):
        return []
    return sorted({item for item in decoded if isinstance(item, str) and item in SUPPORTED_CAPABILITIES})


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def init_device_registry_db() -> None:
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS versal_device_pairings (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                code_hash TEXT NOT NULL UNIQUE,
                label TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                consumed_at INTEGER
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS versal_devices (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                label TEXT NOT NULL,
                platform TEXT NOT NULL,
                requested_capabilities TEXT NOT NULL,
                granted_capabilities TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL CHECK(status IN ('pending', 'active', 'revoked')),
                token_hash TEXT UNIQUE,
                created_at INTEGER NOT NULL,
                approved_at INTEGER,
                revoked_at INTEGER,
                last_seen_at INTEGER,
                token_expires_at INTEGER
            )
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(versal_devices)")}
        if "token_expires_at" not in columns:
            db.execute("ALTER TABLE versal_devices ADD COLUMN token_expires_at INTEGER")
        db.execute(
            "CREATE INDEX IF NOT EXISTS versal_devices_owner_created "
            "ON versal_devices(owner_id, created_at DESC)"
        )


def create_pairing(body: PairingCreateIn, principal: dict) -> dict:
    owner_id = _owner_id(principal)
    now = int(time.time())
    code = secrets.token_urlsafe(36)
    pairing_id = uuid.uuid4().hex
    with connect() as db:
        db.execute(
            "INSERT INTO versal_device_pairings "
            "(id, owner_id, code_hash, label, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (pairing_id, owner_id, _digest(code), body.label.strip(), now, now + PAIRING_TTL_SECONDS),
        )
    return {
        "pairing_id": pairing_id,
        "pairing_code": code,
        "label": body.label.strip(),
        "expires_at": now + PAIRING_TTL_SECONDS,
        "expires_in": PAIRING_TTL_SECONDS,
        "single_use": True,
    }


def claim_pairing(body: PairingClaimIn) -> dict:
    code = body.pairing_code.strip()
    now = int(time.time())
    device_id = uuid.uuid4().hex
    with connect() as db:
        pairing = db.execute(
            "SELECT id, owner_id FROM versal_device_pairings "
            "WHERE code_hash = ? AND consumed_at IS NULL AND expires_at > ?",
            (_digest(code), now),
        ).fetchone()
        if not pairing:
            raise HTTPException(410, "Код сопряжения недействителен, уже использован или истёк")
        updated = db.execute(
            "UPDATE versal_device_pairings SET consumed_at = ? "
            "WHERE id = ? AND consumed_at IS NULL AND expires_at > ?",
            (now, pairing["id"], now),
        )
        if updated.rowcount != 1:
            raise HTTPException(410, "Код сопряжения уже использован или истёк")
        requested = sorted(set(body.requested_capabilities))
        db.execute(
            "INSERT INTO versal_devices "
            "(id, owner_id, label, platform, requested_capabilities, granted_capabilities, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, '[]', 'pending', ?)",
            (
                device_id, pairing["owner_id"], body.device_label.strip(),
                body.platform, json.dumps(requested), now,
            ),
        )
    return {
        "device_id": device_id,
        "status": "pending_approval",
        "message": "Устройство ожидает подтверждения владельца в аккаунте VERSAL.",
        "credential_issued": False,
    }


def list_devices(principal: dict) -> dict:
    owner_id = _owner_id(principal)
    with connect() as db:
        rows = db.execute(
            "SELECT id, label, platform, requested_capabilities, granted_capabilities, "
            "status, created_at, approved_at, revoked_at, last_seen_at "
            "FROM versal_devices WHERE owner_id = ? ORDER BY created_at DESC",
            (owner_id,),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["requested_capabilities"] = _decode_capabilities(item["requested_capabilities"])
        item["granted_capabilities"] = _decode_capabilities(item["granted_capabilities"])
        items.append(item)
    return {"items": items}


def approve_device(device_id: str, body: DeviceApprovalIn, principal: dict) -> dict:
    owner_id = _owner_id(principal)
    token = DEVICE_TOKEN_PREFIX + secrets.token_urlsafe(48)
    now = int(time.time())
    with connect() as db:
        # Acquire the write lock before reading pending status so concurrent
        # approvals produce one token and one deterministic conflict response.
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT requested_capabilities, status FROM versal_devices "
            "WHERE id = ? AND owner_id = ?",
            (device_id, owner_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Устройство не найдено")
        if row["status"] != "pending":
            raise HTTPException(409, "Подтвердить можно только ожидающее устройство")
        requested = set(_decode_capabilities(row["requested_capabilities"]))
        granted = sorted(set(body.granted_capabilities))
        if not set(granted).issubset(requested):
            raise HTTPException(422, "Нельзя выдать разрешение, которое устройство не запрашивало")
        token_expires_at = now + DEVICE_TOKEN_TTL_SECONDS
        updated = db.execute(
            "UPDATE versal_devices SET status = 'active', granted_capabilities = ?, "
            "token_hash = ?, approved_at = ?, token_expires_at = ? "
            "WHERE id = ? AND owner_id = ? AND status = 'pending'",
            (json.dumps(granted), _digest(token), now, token_expires_at, device_id, owner_id),
        )
        if updated.rowcount != 1:
            raise HTTPException(409, "Состояние устройства изменилось; обнови список")
    return {
        "device_id": device_id,
        "status": "active",
        "granted_capabilities": granted,
        "device_token": token,
        "token_displayed_once": True,
        "token_expires_at": token_expires_at,
        "expires_in": DEVICE_TOKEN_TTL_SECONDS,
        "warning": "Сохрани токен в защищённом хранилище устройства. Повторно показать его нельзя.",
    }


def revoke_device(device_id: str, principal: dict) -> dict:
    owner_id = _owner_id(principal)
    now = int(time.time())
    with connect() as db:
        updated = db.execute(
            "UPDATE versal_devices SET status = 'revoked', token_hash = NULL, revoked_at = ? "
            "WHERE id = ? AND owner_id = ? AND status != 'revoked'",
            (now, device_id, owner_id),
        )
        if updated.rowcount != 1:
            raise HTTPException(404, "Активное или ожидающее устройство не найдено")
    return {"device_id": device_id, "status": "revoked", "credential_revoked": True}


def authenticate_device_token(token: str) -> dict:
    if not token or not token.startswith(DEVICE_TOKEN_PREFIX):
        raise HTTPException(401, "Недействительный токен устройства")
    with connect() as db:
        row = db.execute(
            "SELECT id, owner_id, label, platform, granted_capabilities, token_expires_at "
            "FROM versal_devices WHERE token_hash = ? AND status = 'active' "
            "AND token_expires_at > ?",
            (_digest(token), int(time.time())),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Токен устройства истёк, отозван или недействителен")
    with connect() as db:
        db.execute(
            "UPDATE versal_devices SET last_seen_at = ? WHERE id = ? AND status = 'active'",
            (int(time.time()), row["id"]),
        )
    return {
        "device_id": row["id"],
        "owner_id": row["owner_id"],
        "label": row["label"],
        "platform": row["platform"],
        "capabilities": _decode_capabilities(row["granted_capabilities"]),
        "token_expires_at": row["token_expires_at"],
    }


async def device_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(device_bearer),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Требуется токен сопряжённого устройства")
    return authenticate_device_token(credentials.credentials)


@router.post("/pairings")
def create_pairing_endpoint(
    body: PairingCreateIn,
    principal: dict = Depends(user_auth),
):
    return create_pairing(body, principal)


@router.post("/pairings/claim")
def claim_pairing_endpoint(body: PairingClaimIn):
    return claim_pairing(body)


@router.get("/devices")
def list_devices_endpoint(principal: dict = Depends(user_auth)):
    return list_devices(principal)


@router.post("/devices/{device_id}/approve")
def approve_device_endpoint(
    device_id: str,
    body: DeviceApprovalIn,
    principal: dict = Depends(user_auth),
):
    return approve_device(device_id, body, principal)


@router.delete("/devices/{device_id}")
def revoke_device_endpoint(device_id: str, principal: dict = Depends(user_auth)):
    return revoke_device(device_id, principal)


@router.get("/agent/status")
def device_agent_status(device: dict = Depends(device_auth)):
    return {
        "device_id": device["device_id"],
        "status": "active",
        "capabilities": device["capabilities"],
        "remote_commands": False,
        "firmware_write": False,
        "cloud_sync": False,
    }
