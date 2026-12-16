"""Secure email-based password recovery for VERSAL accounts."""
import hashlib
import secrets
import smtplib
import time
from email.message import EmailMessage
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import security
from .config import (
    VERSAL_SMTP_HOST, VERSAL_SMTP_PORT, VERSAL_SMTP_USERNAME,
    VERSAL_SMTP_PASSWORD, VERSAL_SMTP_FROM, VERSAL_SMTP_USE_SSL,
    VERSAL_PASSWORD_RESET_URL,
)

router = APIRouter(prefix="/v1/auth", tags=["account-password-recovery"])
RESET_TTL_SECONDS = 30 * 60
RATE_WINDOW_SECONDS = 60 * 60
RATE_LIMIT = 3


class ResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ResetPassword(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=12, max_length=256)


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _mailer_ready() -> bool:
    return bool(VERSAL_SMTP_HOST and VERSAL_SMTP_FROM and VERSAL_SMTP_PORT)


def _send_reset_email(email: str, token: str) -> None:
    parts = urlsplit(VERSAL_PASSWORD_RESET_URL)
    if parts.scheme != "https" or not parts.netloc:
        raise RuntimeError("Password reset URL must use HTTPS")
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    # Keep the bearer-like reset secret in the URL fragment: fragments are not
    # sent in HTTP requests, Referer headers, or routine server access logs.
    link = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), urlencode({"reset_token": token})))
    message = EmailMessage()
    message["Subject"] = "Восстановление пароля VERSAL AI"
    message["From"] = VERSAL_SMTP_FROM
    message["To"] = email
    message.set_content(
        "Для создания нового пароля VERSAL AI откройте ссылку ниже. "
        "Ссылка действует 30 минут и может быть использована один раз.\n\n"
        + link
        + "\n\nЕсли вы не запрашивали восстановление, просто проигнорируйте письмо."
    )
    if VERSAL_SMTP_USE_SSL:
        with smtplib.SMTP_SSL(VERSAL_SMTP_HOST, VERSAL_SMTP_PORT, timeout=15) as smtp:
            if VERSAL_SMTP_USERNAME:
                smtp.login(VERSAL_SMTP_USERNAME, VERSAL_SMTP_PASSWORD)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(VERSAL_SMTP_HOST, VERSAL_SMTP_PORT, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            if VERSAL_SMTP_USERNAME:
                smtp.login(VERSAL_SMTP_USERNAME, VERSAL_SMTP_PASSWORD)
            smtp.send_message(message)


def _consume_rate_limit(email: str, ip: str) -> bool:
    now = int(time.time())
    bucket = hashlib.sha256((email + "|" + ip).encode("utf-8")).hexdigest()
    with security._db() as db:
        row = db.execute(
            "SELECT window_started, attempts FROM versal_password_reset_limits WHERE bucket_hash = ?",
            (bucket,),
        ).fetchone()
        if row and now - int(row["window_started"]) < RATE_WINDOW_SECONDS:
            if int(row["attempts"]) >= RATE_LIMIT:
                return False
            db.execute(
                "UPDATE versal_password_reset_limits SET attempts = attempts + 1 WHERE bucket_hash = ?",
                (bucket,),
            )
        else:
            db.execute(
                "INSERT OR REPLACE INTO versal_password_reset_limits(bucket_hash, window_started, attempts) VALUES (?, ?, 1)",
                (bucket, now),
            )
    return True


@router.post("/request-password-reset")
def request_password_reset(body: ResetRequest, request: Request):
    email = security._normalize_email(body.email)
    if not _mailer_ready():
        raise HTTPException(503, "Восстановление временно недоступно: почтовая доставка ещё не настроена.")
    ip = request.client.host if request.client else "unknown"
    if not _consume_rate_limit(email, ip):
        raise HTTPException(429, "Слишком много запросов. Попробуй позже.")
    with security._db() as db:
        user = db.execute(
            "SELECT id FROM versal_users WHERE email = ? AND disabled = 0", (email,)
        ).fetchone()
    # Do not disclose whether the address has an account.
    generic = {"message": "Если аккаунт существует, письмо с инструкциями будет отправлено."}
    if not user:
        return generic
    raw_token = secrets.token_urlsafe(32)
    digest = _token_digest(raw_token)
    now = int(time.time())
    with security._db() as db:
        db.execute("DELETE FROM versal_password_reset_tokens WHERE user_id = ?", (user["id"],))
        db.execute(
            "INSERT INTO versal_password_reset_tokens(token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (digest, user["id"], now + RESET_TTL_SECONDS, now),
        )
    try:
        _send_reset_email(email, raw_token)
    except Exception as exc:
        with security._db() as db:
            db.execute("DELETE FROM versal_password_reset_tokens WHERE token_hash = ?", (digest,))
        raise HTTPException(503, "Не удалось отправить письмо. Попробуй позже.") from exc
    return generic


@router.post("/reset-password")
def reset_password(body: ResetPassword):
    now = int(time.time())
    digest = _token_digest(body.token)
    with security._db() as db:
        # Atomic consume prevents two simultaneous requests from using one link.
        row = db.execute(
            "DELETE FROM versal_password_reset_tokens WHERE token_hash = ? AND expires_at > ? RETURNING user_id",
            (digest, now),
        ).fetchone()
        if not row:
            raise HTTPException(400, "Ссылка недействительна или срок её действия истёк.")
        user_id = row["user_id"]
        db.execute(
            "UPDATE versal_users SET password_hash = ?, token_version = token_version + 1 WHERE id = ?",
            (security._hash_password(body.password), user_id),
        )
        db.execute("DELETE FROM versal_password_reset_tokens WHERE user_id = ?", (user_id,))
    return {"password_reset": True, "message": "Пароль изменён. Войди с новым паролем."}
