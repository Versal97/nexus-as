import secrets
import os
from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from .config import API_TOKEN

bearer_scheme = HTTPBearer(auto_error=False)


def auth(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)):
    if not API_TOKEN:
        raise HTTPException(503, "NEXUS_API_TOKEN не настроен")
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not secrets.compare_digest(credentials.credentials, API_TOKEN)
    ):
        raise HTTPException(401, "Неверный токен")


def backup_auth(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)):
    backup_token = os.getenv("NEXUS_BACKUP_TOKEN", "").strip()
    if not backup_token:
        raise HTTPException(503, "Резервное копирование не настроено")
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not secrets.compare_digest(credentials.credentials, backup_token)
    ):
        raise HTTPException(401, "Недействительная авторизация резервного копирования")
