import hashlib
import hmac
import inspect
import re
import secrets
import time
import uuid
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from .config import API_TOKEN, NEXUS_BACKUP_TOKEN, VERSAL_AUTH_SECRET, VERSAL_REGISTRATION_ENABLED

bearer_scheme = HTTPBearer(auto_error=False)
router = APIRouter(prefix="/v1/auth", tags=["account-authentication"])
PASSWORD_ITERATIONS = 310_000
MIN_PASSWORD_VERIFY_ITERATIONS = 100_000
MAX_PASSWORD_VERIFY_ITERATIONS = 2_000_000
REGISTRATION_IP_LIMIT = 10
REGISTRATION_WINDOW_SECONDS = 15 * 60
REGISTRATION_BLOCK_SECONDS = 15 * 60
ACCESS_TOKEN_TTL_SECONDS = 12 * 60 * 60
LOGIN_FAILURE_LIMIT = 5
LOGIN_FAILURE_WINDOW_SECONDS = 15 * 60
LOGIN_IP_FAILURE_LIMIT = 20
LOGIN_BLOCK_SECONDS = 15 * 60
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class AccountCredentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


def _signing_secret() -> str:
    secret = (VERSAL_AUTH_SECRET or API_TOKEN).strip()
    if len(secret) < 32:
        raise HTTPException(503, "Авторизация аккаунтов временно не настроена")
    return secret


def _db():
    from .db import connect
    return connect()


def init_identity_db():
    with _db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS versal_users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                disabled INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS versal_users_email ON versal_users(email)"
        )
        db.execute("""
            CREATE TABLE IF NOT EXISTS versal_revoked_tokens (
                jti TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            )
        """)
        db.execute("DELETE FROM versal_revoked_tokens WHERE expires_at <= ?", (int(time.time()),))
        db.execute("""
            CREATE TABLE IF NOT EXISTS versal_login_attempts (
                attempt_key TEXT PRIMARY KEY,
                failures INTEGER NOT NULL,
                window_started_at INTEGER NOT NULL,
                blocked_until INTEGER NOT NULL DEFAULT 0,
                updated_at INTEGER NOT NULL
            )
        """)
        db.execute(
            "DELETE FROM versal_login_attempts WHERE updated_at <= ?",
            (int(time.time()) - 24 * 60 * 60,),
        )


def _normalize_email(value: str) -> str:
    email = value.strip().casefold()
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(422, "Укажи корректный адрес электронной почты")
    return email


def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "$".join((
        "pbkdf2_sha256", str(PASSWORD_ITERATIONS), salt.hex(), digest.hex()
    ))


def _verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, digest_hex = encoded.split("$", 3)
        if (
            algorithm != "pbkdf2_sha256"
            or not iterations_text.isascii()
            or not iterations_text.isdecimal()
            or not re.fullmatch(r"[0-9a-fA-F]{32}", salt_hex)
            or not re.fullmatch(r"[0-9a-fA-F]{64}", digest_hex)
        ):
            return False
        iterations = int(iterations_text)
        # Bound database-controlled work before PBKDF2 to prevent CPU denial of service.
        if not MIN_PASSWORD_VERIFY_ITERATIONS <= iterations <= MAX_PASSWORD_VERIFY_ITERATIONS:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iterations
        )
        return hmac.compare_digest(digest.hex(), digest_hex.lower())
    except (AttributeError, ValueError, TypeError):
        return False


def _login_rate_keys(email: str, client_ip: str) -> tuple[tuple[str, int], ...]:
    """Create secret-keyed account/IP buckets; raw identifiers are never stored."""
    secret = _signing_secret().encode("utf-8")
    account_key = hmac.new(
        secret, b"versal-login-account:" + email.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    ip_key = hmac.new(
        secret, b"versal-login-ip:" + client_ip.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return ((account_key, LOGIN_FAILURE_LIMIT), (ip_key, LOGIN_IP_FAILURE_LIMIT))


def _login_client_ip(request: Request) -> str:
    client = getattr(request, "client", None)
    host = getattr(client, "host", None)
    return host if isinstance(host, str) and host else "unknown"


def _login_blocked_until(rate_keys: tuple[tuple[str, int], ...], now: int) -> int:
    with _db() as db:
        placeholders = ",".join("?" for _ in rate_keys)
        rows = db.execute(
            f"SELECT blocked_until FROM versal_login_attempts WHERE attempt_key IN ({placeholders})",
            tuple(key for key, _ in rate_keys),
        ).fetchall()
    return max((int(row["blocked_until"] or 0) for row in rows), default=0)


def _reserve_login_attempts(rate_keys: tuple[tuple[str, int], ...], now: int) -> int:
    """Atomically reserve bounded login attempts before expensive password hashing."""
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        rows = {}
        blocked_until = 0
        for attempt_key, limit in rate_keys:
            row = db.execute(
                "SELECT failures, window_started_at, blocked_until "
                "FROM versal_login_attempts WHERE attempt_key = ?",
                (attempt_key,),
            ).fetchone()
            rows[attempt_key] = row
            if row is None:
                continue
            existing_block = int(row["blocked_until"] or 0)
            if existing_block > now:
                blocked_until = max(blocked_until, existing_block)
                continue
            if now - int(row["window_started_at"]) >= LOGIN_FAILURE_WINDOW_SECONDS:
                continue
            failures = int(row["failures"])
            if failures >= limit:
                blocked_until = max(blocked_until, now + LOGIN_BLOCK_SECONDS)

        if blocked_until:
            for attempt_key, limit in rate_keys:
                row = rows[attempt_key]
                if row is None or now - int(row["window_started_at"]) >= LOGIN_FAILURE_WINDOW_SECONDS:
                    continue
                if int(row["failures"]) >= limit:
                    db.execute(
                        "UPDATE versal_login_attempts SET blocked_until = ?, updated_at = ? "
                        "WHERE attempt_key = ?",
                        (blocked_until, now, attempt_key),
                    )
            return blocked_until

        for attempt_key, limit in rate_keys:
            row = rows[attempt_key]
            if row is None or now - int(row["window_started_at"]) >= LOGIN_FAILURE_WINDOW_SECONDS:
                db.execute(
                    "INSERT OR REPLACE INTO versal_login_attempts "
                    "(attempt_key, failures, window_started_at, blocked_until, updated_at) "
                    "VALUES (?, 1, ?, 0, ?)",
                    (attempt_key, now, now),
                )
                continue
            failures = int(row["failures"]) + 1
            blocked = now + LOGIN_BLOCK_SECONDS if failures >= limit else 0
            db.execute(
                "UPDATE versal_login_attempts SET failures = ?, blocked_until = ?, updated_at = ? "
                "WHERE attempt_key = ?",
                (failures, blocked, now, attempt_key),
            )
        return 0

def _registration_rate_key(client_ip: str) -> str:
    """Return a keyed IP bucket without persisting the raw address."""
    secret = _signing_secret().encode("utf-8")
    return hmac.new(
        secret, b"versal-registration-ip:" + client_ip.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _consume_registration_attempt(client_ip: str, now: int) -> int:
    """Atomically consume one registration attempt; return retry time if blocked."""
    attempt_key = _registration_rate_key(client_ip)
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT failures, window_started_at, blocked_until "
            "FROM versal_login_attempts WHERE attempt_key = ?",
            (attempt_key,),
        ).fetchone()
        if row and int(row["blocked_until"] or 0) > now:
            return int(row["blocked_until"])
        if row is None or now - int(row["window_started_at"]) >= REGISTRATION_WINDOW_SECONDS:
            db.execute(
                "INSERT OR REPLACE INTO versal_login_attempts "
                "(attempt_key, failures, window_started_at, blocked_until, updated_at) "
                "VALUES (?, 1, ?, 0, ?)",
                (attempt_key, now, now),
            )
            return 0
        failures = int(row["failures"]) + 1
        blocked_until = (
            now + REGISTRATION_BLOCK_SECONDS
            if failures >= REGISTRATION_IP_LIMIT else 0
        )
        db.execute(
            "UPDATE versal_login_attempts SET failures = ?, blocked_until = ?, updated_at = ? "
            "WHERE attempt_key = ?",
            (failures, blocked_until, now, attempt_key),
        )
        return 0

def _clear_login_attempts(rate_keys: tuple[tuple[str, int], ...]) -> None:
    with _db() as db:
        db.executemany(
            "DELETE FROM versal_login_attempts WHERE attempt_key = ?",
            [(key,) for key, _ in rate_keys],
        )


def _issue_access_token(user_id: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": user_id,
            "typ": "access",
            "iat": now,
            "exp": now + ACCESS_TOKEN_TTL_SECONDS,
            "jti": uuid.uuid4().hex,
            "iss": "versal-ai",
        },
        _signing_secret(),
        algorithm="HS256",
    )


def _decode_access_payload(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            _signing_secret(),
            algorithms=["HS256"],
            issuer="versal-ai",
            options={"require": ["sub", "typ", "iat", "exp", "jti", "iss"]},
        )
        if payload.get("typ") != "access":
            raise ValueError("wrong token type")
        return payload
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        raise HTTPException(401, "Сеанс входа недействителен или истёк")


def _decode_access_token(token: str) -> str:
    return str(_decode_access_payload(token)["sub"])


def create_signed_session_id(user_id: str, nonce: Optional[str] = None) -> str:
    nonce = nonce or uuid.uuid4().hex
    if not re.fullmatch(r"[a-f0-9]{32}", nonce):
        raise HTTPException(422, "Недопустимый идентификатор сессии")
    payload = f"u1.{user_id}.{nonce}"
    signature = hmac.new(
        _signing_secret().encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()[:32]
    return f"{payload}.{signature}"


def verify_signed_session_id(session_id: str, user_id: str) -> bool:
    try:
        version, owner_id, nonce, signature = session_id.split(".", 3)
        if version != "u1" or owner_id != user_id or len(nonce) != 32:
            return False
        payload = f"{version}.{owner_id}.{nonce}"
        expected = hmac.new(
            _signing_secret().encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()[:32]
        return hmac.compare_digest(signature, expected)
    except (AttributeError, ValueError, HTTPException):
        return False


def _model_has_session_field(model_type) -> bool:
    fields = getattr(model_type, "model_fields", None) or getattr(model_type, "__fields__", {})
    return "session_id" in fields


def _route_requires_session(request: Request) -> bool:
    route = request.scope.get("route")
    dependant = getattr(route, "dependant", None)
    if dependant is not None:
        query_and_path = (
            list(getattr(dependant, "query_params", []))
            + list(getattr(dependant, "path_params", []))
        )
        if any(getattr(parameter, "name", None) == "session_id" for parameter in query_and_path):
            return True
        for parameter in getattr(dependant, "body_params", []):
            model_type = getattr(parameter, "type_", None)
            if (
                getattr(parameter, "name", None) == "session_id"
                or _model_has_session_field(model_type)
            ):
                return True

    endpoint = getattr(route, "endpoint", None)
    if endpoint is None:
        return False
    try:
        parameters = inspect.signature(endpoint).parameters.values()
    except (TypeError, ValueError):
        return False
    for parameter in parameters:
        if parameter.name == "session_id" or _model_has_session_field(parameter.annotation):
            return True
    return False


async def _request_session_ids(request: Request) -> list[str]:
    """Collect every session identifier consumed by a route, without source substitution."""
    route = request.scope.get("route")
    dependant = getattr(route, "dependant", None)
    query_required = False
    path_required = False
    body_required = False

    if dependant is not None:
        query_required = any(
            getattr(parameter, "name", None) == "session_id"
            for parameter in getattr(dependant, "query_params", [])
        )
        path_required = any(
            getattr(parameter, "name", None) == "session_id"
            for parameter in getattr(dependant, "path_params", [])
        )
        body_required = any(
            getattr(parameter, "name", None) == "session_id"
            or _model_has_session_field(getattr(parameter, "type_", None))
            for parameter in getattr(dependant, "body_params", [])
        )
    else:
        endpoint = getattr(route, "endpoint", None)
        if endpoint is not None:
            try:
                parameters = inspect.signature(endpoint).parameters.values()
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
            return []
        session_ids.extend(values)
    if path_required:
        value = request.path_params.get("session_id")
        if not isinstance(value, str) or not value:
            return []
        session_ids.append(value)
    if body_required:
        if request.method not in {"POST", "PUT", "PATCH"}:
            return []
        content_type = request.headers.get("content-type", "").lower()
        body_values = []
        if "application/json" in content_type or not content_type:
            try:
                body = await request.json()
            except Exception:
                body = None
            if isinstance(body, dict) and "session_id" in body:
                body_values.append(body.get("session_id"))
        elif (
            "application/x-www-form-urlencoded" in content_type
            or "multipart/form-data" in content_type
        ):
            try:
                form = await request.form()
                body_values.extend(form.getlist("session_id"))
            except Exception:
                return []
        if not body_values or any(
            not isinstance(value, str) or not value for value in body_values
        ):
            return []
        session_ids.extend(body_values)
    return session_ids


async def user_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
):
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(401, "Требуется вход в аккаунт VERSAL")
    payload = _decode_access_payload(credentials.credentials)
    user_id = str(payload["sub"])
    token_id = str(payload["jti"])
    with _db() as db:
        row = db.execute(
            "SELECT id, email, disabled FROM versal_users WHERE id = ?", (user_id,)
        ).fetchone()
        revoked = db.execute(
            "SELECT 1 FROM versal_revoked_tokens WHERE jti = ? AND expires_at > ?",
            (token_id, int(time.time())),
        ).fetchone()
    if not row or row["disabled"] or revoked:
        raise HTTPException(401, "Аккаунт не найден, отключён или выполнен выход")
    return {
        "user_id": row["id"],
        "email": row["email"],
        "token_id": token_id,
        "token_expires_at": int(payload["exp"]),
    }


async def auth(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
):
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(401, "Неверная авторизация")
    presented = credentials.credentials
    if API_TOKEN and secrets.compare_digest(presented, API_TOKEN):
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
    if _route_requires_session(request):
        session_ids = await _request_session_ids(request)
        if not session_ids or any(
            not verify_signed_session_id(session_id, principal["user_id"])
            for session_id in session_ids
        ):
            raise HTTPException(
                403,
                "Сессия отсутствует или не принадлежит этому аккаунту. Создай новую сессию входа.",
            )
    return {"type": "user", **principal}


@router.post("/register")
def register_account(body: AccountCredentials, request: Request):
    if not VERSAL_REGISTRATION_ENABLED:
        raise HTTPException(403, "Регистрация новых аккаунтов временно закрыта")
    email = _normalize_email(body.email)
    if len(body.password) < 12:
        raise HTTPException(422, "Пароль должен содержать не менее 12 символов")
    _signing_secret()
    now = int(time.time())
    retry_at = _consume_registration_attempt(_login_client_ip(request), now)
    if retry_at:
        raise HTTPException(
            429,
            "Слишком много попыток регистрации с этого адреса. Повтори позже.",
            headers={"Retry-After": str(max(1, retry_at - now))},
        )
    user_id = uuid.uuid4().hex
    try:
        with _db() as db:
            db.execute(
                "INSERT INTO versal_users(id, email, password_hash) VALUES (?, ?, ?)",
                (user_id, email, _hash_password(body.password)),
            )
    except Exception as exc:
        if "unique" in str(exc).casefold() or "constraint" in str(exc).casefold():
            raise HTTPException(409, "Этот адрес уже используется") from exc
        raise HTTPException(503, "Хранилище аккаунтов временно недоступно") from exc
    return {
        "access_token": _issue_access_token(user_id),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_TTL_SECONDS,
        "user": {"id": user_id, "email": email},
    }


@router.post("/login")
def login_account(body: AccountCredentials, request: Request):
    email = _normalize_email(body.email)
    rate_keys = _login_rate_keys(email, _login_client_ip(request))
    now = int(time.time())
    blocked_until = _reserve_login_attempts(rate_keys, now)
    if blocked_until > now:
        raise HTTPException(
            429,
            "Слишком много неудачных попыток входа. Повтори попытку позже.",
            headers={"Retry-After": str(max(1, blocked_until - now))},
        )
    with _db() as db:
        row = db.execute(
            "SELECT id, email, password_hash, disabled FROM versal_users WHERE email = ?",
            (email,),
        ).fetchone()
    if not row or row["disabled"] or not _verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Неверный адрес электронной почты или пароль")
    _clear_login_attempts(rate_keys)
    return {
        "access_token": _issue_access_token(row["id"]),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_TTL_SECONDS,
        "user": {"id": row["id"], "email": row["email"]},
    }


class SessionCreateIn(BaseModel):
    client_session_id: Optional[str] = Field(default=None, min_length=32, max_length=36)


@router.post("/session")
def create_account_session(
    body: Optional[SessionCreateIn] = None,
    principal: dict = Depends(user_auth),
):
    client_id = (body.client_session_id or "").replace("-", "") if body else ""
    if client_id and not re.fullmatch(r"[a-f0-9]{32}", client_id):
        raise HTTPException(422, "Недопустимый идентификатор сессии")
    return {
        "session_id": create_signed_session_id(principal["user_id"], client_id or None),
        "profile_session_id": create_signed_session_id(principal["user_id"], "0" * 32),
        "user_id": principal["user_id"],
    }


@router.get("/me")
def get_account_profile(principal: dict = Depends(user_auth)):
    return {"id": principal["user_id"], "email": principal["email"]}


@router.post("/logout")
def logout_account(principal: dict = Depends(user_auth)):
    with _db() as db:
        db.execute(
            "INSERT OR IGNORE INTO versal_revoked_tokens(jti, user_id, expires_at) "
            "VALUES (?, ?, ?)",
            (principal["token_id"], principal["user_id"], principal["token_expires_at"]),
        )
    return {"logged_out": True}


def backup_auth(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)):
    backup_token = NEXUS_BACKUP_TOKEN
    if not backup_token:
        raise HTTPException(503, "Резервное копирование не настроено")
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not secrets.compare_digest(credentials.credentials, backup_token)
    ):
        raise HTTPException(401, "Недействительная авторизация резервного копирования")
