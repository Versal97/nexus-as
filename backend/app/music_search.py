"""Audio fingerprint lookup for identifying songs from an uploaded recording.

Requires AUDD_API_TOKEN on the backend. Audio bytes are forwarded to AudD over HTTPS;
the provider key is never sent to the browser or returned to the caller.
"""
import json
import os
import uuid
import urllib.error
import urllib.request
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from .security import auth

router = APIRouter(prefix="/v1/music", tags=["music discovery"])
MAX_AUDIO_BYTES = 20 * 1024 * 1024
ALLOWED_MIME = {
    "audio/mpeg", "audio/mp3", "audio/mp4", "audio/m4a", "audio/x-m4a",
    "audio/aac", "audio/wav", "audio/x-wav", "audio/flac", "audio/ogg",
    "audio/webm", "audio/opus", "application/octet-stream",
}


def parse_audd_result(payload: object) -> dict:
    """Return a small, safe metadata object from the provider response."""
    if not isinstance(payload, dict) or payload.get("status") != "success":
        raise ValueError("provider_error")
    result = payload.get("result")
    if not isinstance(result, dict):
        return {"matched": False, "message": "Совпадение не найдено. Попробуй более чистый или длинный фрагмент."}
    title = str(result.get("title") or "").strip()[:300]
    artist = str(result.get("artist") or "").strip()[:300]
    if not title and not artist:
        return {"matched": False, "message": "Провайдер не смог определить композицию."}
    spotify = result.get("spotify") if isinstance(result.get("spotify"), dict) else {}
    apple = result.get("apple_music") if isinstance(result.get("apple_music"), dict) else {}
    links = []
    for label, value in (
        ("Spotify", spotify.get("external_urls", {}).get("spotify") if isinstance(spotify.get("external_urls"), dict) else None),
        ("Apple Music", apple.get("url")),
        ("Источник", result.get("song_link")),
    ):
        if isinstance(value, str) and value.startswith("https://") and all(x.get("url") != value for x in links):
            links.append({"label": label, "url": value[:1000]})
    return {
        "matched": True,
        "title": title or "Название не указано",
        "artist": artist or "Исполнитель не указан",
        "album": str(result.get("album") or "")[:300],
        "release_date": str(result.get("release_date") or "")[:40],
        "links": links,
    }


def _multipart(boundary: str, filename: str, mime: str, audio: bytes, token: str) -> bytes:
    safe_name = filename.replace('"', "").replace("\\r", "").replace("\\n", "")[:120] or "audio.m4a"
    parts = [
        f"--{boundary}\\r\\nContent-Disposition: form-data; name=\"api_token\"\\r\\n\\r\\n{token}\\r\\n",
        f"--{boundary}\\r\\nContent-Disposition: form-data; name=\"return\"\\r\\n\\r\\nspotify,apple_music\\r\\n",
        f"--{boundary}\\r\\nContent-Disposition: form-data; name=\"file\"; filename=\"{safe_name}\"\\r\\nContent-Type: {mime}\\r\\n\\r\\n",
    ]
    return "".join(parts).encode("utf-8") + audio + f"\\r\\n--{boundary}--\\r\\n".encode("ascii")


@router.post("/identify", dependencies=[Depends(auth)])
def identify_song(file: UploadFile = File(...)):
    token = os.getenv("AUDD_API_TOKEN", "").strip()
    if not token:
        raise HTTPException(503, "Поиск песен пока не подключён: на сервере не настроен музыкальный провайдер.")
    filename = (file.filename or "audio.m4a").replace("\\\\", "/").rsplit("/", 1)[-1]
    mime = (file.content_type or "application/octet-stream").split(";", 1)[0].lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(415, "Этот формат аудио не поддерживается. Используй MP3, M4A, WAV, AAC, FLAC, OGG или WebM.")
    audio = file.file.read(MAX_AUDIO_BYTES + 1)
    if not audio:
        raise HTTPException(400, "Аудиофайл пустой.")
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Файл больше 20 МБ.")
    boundary = "versal-" + uuid.uuid4().hex
    body = _multipart(boundary, filename, mime, audio, token)
    request = urllib.request.Request(
        "https://api.audd.io/",
        data=body,
        method="POST",
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
        return {"provider": "AudD", **parse_audd_result(payload)}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(503, "Музыкальный провайдер не принял серверную конфигурацию.")
        if exc.code == 429:
            raise HTTPException(429, "Лимит поиска песен у провайдера исчерпан. Попробуй позже.")
        raise HTTPException(502, "Музыкальный провайдер временно недоступен.")
    except urllib.error.URLError:
        raise HTTPException(502, "Не удалось связаться с сервисом распознавания музыки.")
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise HTTPException(502, "Сервис распознавания вернул некорректный ответ.")
