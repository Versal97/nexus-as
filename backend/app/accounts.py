import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .config import API_TOKEN
from .db import connect

router = APIRouter(prefix="/v1/account", tags=["account"])
bearer = HTTPBearer(auto_error=False)
_EMAIL = re.compile(r"^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,30}$")
_ISSUER = "versal-ai"


def _signing_key() -> bytes:
    if not API_TOKEN or len(API_TOKEN) < 32:
        raise HTTPException(503, "Аккаунты временно недоступны: серверная авторизация не настроена.")
    return hashlib.sha256(("VERSAL account JWT v1:" + API_TOKEN).encode("utf-8")).digest()


def _hash_password(password: str, salt: bytes) -> str:
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=64)
    return derived.hex()


def _issue_token(user_id: int, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "email": email, "iss": _ISSUER,
         "iat": now, "exp": now + timedelta(days=7)},
        _signing_key(), algorithm="HS256"
    )


def current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer)):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Войди в аккаунт VERSAL AI.")
    try:
        payload = jwt.decode(credentials.credentials, _signing_key(), algorithms=["HS256"], issuer=_ISSUER)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise HTTPException(401, "Сеанс аккаунта истёк или недействителен. Войди снова.")
    with connect() as db:
        user = db.execute(
            "SELECT id, email, created_at FROM users WHERE id = ? AND disabled = 0",
            (user_id,),
        ).fetchone()
    if not user:
        raise HTTPException(401, "Аккаунт не найден или отключён.")
    return {"id": user["id"], "email": user["email"], "created_at": user["created_at"]}


class CredentialsIn(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=12, max_length=128)


@router.post("/register")
def register(body: CredentialsIn):
    email = body.email.strip().lower()
    if not _EMAIL.fullmatch(email):
        raise HTTPException(422, "Укажи корректный адрес электронной почты.")
    if len(body.password) < 12:
        raise HTTPException(422, "Пароль должен содержать не менее 12 символов.")
    salt = secrets.token_bytes(16)
    password_hash = _hash_password(body.password, salt)
    try:
        with connect() as db:
            cursor = db.execute(
                "INSERT INTO users(email, password_hash, password_salt) VALUES (?, ?, ?)",
                (email, password_hash, salt.hex()),
            )
            user_id = cursor.lastrowid
    except Exception as exc:
        if "unique" in str(exc).lower() or "constraint" in str(exc).lower():
            raise HTTPException(409, "Аккаунт с такой почтой уже существует.")
        raise
    return {"access_token": _issue_token(user_id, email), "token_type": "bearer",
            "expires_in": 604800, "user": {"id": user_id, "email": email}}


@router.post("/login")
def login(body: CredentialsIn):
    email = body.email.strip().lower()
    with connect() as db:
        user = db.execute(
            "SELECT id, email, password_hash, password_salt FROM users WHERE email = ? AND disabled = 0",
            (email,),
        ).fetchone()
    # Perform a password hash even for unknown addresses to reduce account enumeration timing.
    salt = bytes.fromhex(user["password_salt"]) if user else bytes(16)
    candidate = _hash_password(body.password, salt)
    if not user or not hmac.compare_digest(candidate, user["password_hash"]):
        raise HTTPException(401, "Неверная почта или пароль.")
    return {"access_token": _issue_token(user["id"], user["email"]), "token_type": "bearer",
            "expires_in": 604800, "user": {"id": user["id"], "email": user["email"]}}


@router.get("/me")
def me(user=Depends(current_user)):
    return {"user": user}
