"""Session-scoped persistent attachment library for VERSAL AI.

Files are stored in the configured application database. For durable retention on
Render, configure Turso or a persistent disk as documented in PERSISTENT_STORAGE.md.
"""
import hashlib
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from .db import connect
from .security import auth, verify_signed_session_id
from .document_extractors import (
    MAX_EXTRACTED_CHARS,
    extract_docx_text,
    extract_tabular_or_presentation_text,
    extract_zip_members,
)

router = APIRouter()
MAX_FILE_BYTES = 40 * 1024 * 1024
MAX_SESSION_BYTES = 250 * 1024 * 1024


def _owner(principal: dict) -> str:
    return str(principal.get("user_id") or principal.get("type") or "legacy")


def _validate_upload_session(principal: dict, session_id: str) -> None:
    """Require account-owned signed sessions for multipart uploads.

    The generic auth dependency cannot infer session_id from a multipart form
    body, so this endpoint must enforce the same ownership check explicitly.
    Service-token uploads remain available for trusted internal operations.
    """
    if principal.get("type") == "user" and not verify_signed_session_id(
        session_id, str(principal.get("user_id") or "")
    ):
        raise HTTPException(403, "Сессия отсутствует или не принадлежит этому аккаунту.")


def _safe_name(name: str) -> str:
    value = str(name or "attachment").replace("\\", "/").strip()
    parts = value.split("/")
    if value.startswith("/") or any(part in {"", ".", ".."} for part in parts) or ":" in parts[0]:
        raise HTTPException(400, "Небезопасный путь к файлу.")
    if len(value) > 1024:
        raise HTTPException(400, "Слишком длинное имя файла.")
    return value


def _validate_chat_upload_record(filename: str, content: bytes, source: str) -> None:
    """Validate chat attachments before persisting them in the user's library.

    The chat route records uploads before handing them to the model. Keep invalid
    PDFs, malformed office files, and broken ZIP members out of persistent storage
    even when that route rejects the request immediately afterward.
    """
    if source not in {"chat_upload", "zip_member"}:
        return

    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(400, "Файл не похож на корректный PDF: " + filename)
        return

    if source == "chat_upload" and extension == "zip":
        try:
            members = extract_zip_members(content)
            attachable = False
            for member_name, member_extension, member_data in members:
                if member_extension == "pdf":
                    if not member_data.startswith(b"%PDF-"):
                        raise ValueError("Файл " + member_name + " не является корректным PDF.")
                    attachable = True
                    continue
                extracted = extract_stored_document_text(member_name, member_data)
                if extracted["text"].strip():
                    attachable = True
            if not attachable:
                raise ValueError("В ZIP нет документов с доступным для анализа содержимым.")
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(400, "Не удалось проверить ZIP «" + filename + "»: " + str(exc)) from exc
        return

    try:
        extract_stored_document_text(filename, content)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(400, str(exc)) from exc


def init_file_library_db():
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS file_library ("
            "id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, session_id TEXT NOT NULL, "
            "filename TEXT NOT NULL, media_type TEXT NOT NULL, file_size INTEGER NOT NULL, "
            "sha256 TEXT NOT NULL, content BLOB NOT NULL, source TEXT NOT NULL DEFAULT 'upload', "
            "created_at TEXT NOT NULL)"
        )
        db.execute("CREATE INDEX IF NOT EXISTS file_library_owner_session ON file_library(owner_id, session_id, created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS file_library_sha ON file_library(owner_id, session_id, sha256)")


def save_file_record(principal: dict, session_id: str, filename: str, content: bytes,
                     media_type: str = "application/octet-stream", source: str = "upload") -> dict:
    if not session_id or len(session_id) > 128:
        raise HTTPException(400, "Некорректный идентификатор диалога.")
    filename = _safe_name(filename)
    if not content or len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, "Файл пуст или превышает лимит 40 МБ.")
    _validate_chat_upload_record(filename, content, source)
    owner_id = _owner(principal)
    digest = hashlib.sha256(content).hexdigest()
    file_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        # Serialize deduplication and quota accounting before reading current usage.
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT id FROM file_library WHERE owner_id=? AND session_id=? AND sha256=? AND filename=?",
            (owner_id, session_id, digest, filename),
        ).fetchone()
        if existing:
            return {"id": existing["id"], "filename": filename, "size": len(content), "sha256": digest, "duplicate": True}
        usage = db.execute(
            "SELECT COALESCE(SUM(file_size), 0) AS total FROM file_library WHERE owner_id=? AND session_id=?",
            (owner_id, session_id),
        ).fetchone()
        if int(usage["total"] or 0) + len(content) > MAX_SESSION_BYTES:
            raise HTTPException(413, "Хранилище этого диалога достигло лимита 250 МБ.")
        db.execute(
            "INSERT INTO file_library(id, owner_id, session_id, filename, media_type, file_size, sha256, content, source, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (file_id, owner_id, session_id, filename, media_type or "application/octet-stream",
             len(content), digest, content, source, created_at),
        )
    return {"id": file_id, "filename": filename, "size": len(content), "sha256": digest, "duplicate": False}


def extract_stored_document_text(filename: str, content: bytes) -> dict:
    """Extract bounded text offline; never execute document content or call a model."""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension in {"txt", "md"}:
        try:
            extracted = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Текстовый документ должен быть в кодировке UTF-8.") from exc
        if len(extracted) > MAX_EXTRACTED_CHARS:
            raise ValueError("В документе больше 100 000 символов текста.")
        files = [{"filename": filename, "characters": len(extracted)}]
    elif extension == "docx":
        extracted = extract_docx_text(content)
        files = [{"filename": filename, "characters": len(extracted)}]
    elif extension in {"csv", "xlsx", "pptx"}:
        extracted = extract_tabular_or_presentation_text(extension, content)
        files = [{"filename": filename, "characters": len(extracted)}]
    elif extension == "zip":
        members = extract_zip_members(content)
        chunks = []
        files = []
        skipped = []
        total = 0
        for member_name, member_extension, member_data in members:
            if member_extension == "pdf":
                skipped.append(member_name)
                continue
            if member_extension == "docx":
                member_text = extract_docx_text(member_data)
            elif member_extension in {"csv", "xlsx", "pptx"}:
                member_text = extract_tabular_or_presentation_text(member_extension, member_data)
            else:
                try:
                    member_text = member_data.decode("utf-8-sig")
                except UnicodeDecodeError as exc:
                    raise ValueError("Текстовый файл внутри ZIP должен быть UTF-8: " + member_name) from exc
            if not member_text.strip():
                continue
            total += len(member_text)
            if total > MAX_EXTRACTED_CHARS:
                raise ValueError("Суммарный текст архива превышает 100 000 символов.")
            chunks.append("===== " + member_name + " =====\n" + member_text)
            files.append({"filename": member_name, "characters": len(member_text)})
        if not chunks:
            raise ValueError("В архиве нет поддерживаемых текстовых документов; PDF извлекается отдельно.")
        extracted = "\n\n".join(chunks)
        if skipped:
            files.extend({"filename": name, "status": "pdf_text_extraction_not_available"} for name in skipped)
    else:
        raise ValueError("Офлайн-извлечение поддерживает TXT, MD, DOCX, CSV, XLSX, PPTX и ZIP. PDF требует отдельного анализатора.")
    return {
        "text": extracted,
        "characters": len(extracted),
        "files": files,
        "offline": True,
        "provider_requests": 0,
        "code_execution": False,
        "document_content_is_untrusted": True,
    }


@router.post("/v1/files")
async def upload_file(session_id: str = Form(...), file: UploadFile = File(...),
                      principal: dict = Depends(auth)):
    _validate_upload_session(principal, session_id)
    filename = _safe_name(file.filename or "attachment")
    content = await file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, "Файл превышает лимит 40 МБ.")
    result = save_file_record(principal, session_id, filename, content,
                              file.content_type or "application/octet-stream")
    return {"status": "stored", **result}


@router.get("/v1/files")
def list_files(session_id: str = Query(..., min_length=1, max_length=128),
               q: str = Query(default="", max_length=200),
               principal: dict = Depends(auth)):
    owner_id = _owner(principal)
    with connect() as db:
        if q.strip():
            rows = db.execute(
                "SELECT id, filename, media_type, file_size, sha256, source, created_at "
                "FROM file_library WHERE owner_id=? AND session_id=? AND lower(filename) LIKE ? "
                "ORDER BY created_at DESC LIMIT 100",
                (owner_id, session_id, "%" + q.strip().lower() + "%"),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id, filename, media_type, file_size, sha256, source, created_at "
                "FROM file_library WHERE owner_id=? AND session_id=? "
                "ORDER BY created_at DESC LIMIT 100",
                (owner_id, session_id),
            ).fetchall()
        total = db.execute(
            "SELECT COALESCE(SUM(file_size), 0) AS total, COUNT(*) AS count FROM file_library WHERE owner_id=? AND session_id=?",
            (owner_id, session_id),
        ).fetchone()
    return {"items": [dict(row) for row in rows], "count": int(total["count"]),
            "stored_bytes": int(total["total"]), "limit_bytes": MAX_SESSION_BYTES}


@router.get("/v1/files/{file_id}")
def download_file(file_id: str, principal: dict = Depends(auth)):
    with connect() as db:
        row = db.execute(
            "SELECT filename, media_type, content, sha256 FROM file_library WHERE id=? AND owner_id=?",
            (file_id, _owner(principal)),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Файл не найден.")
    safe_download_name = row["filename"].replace('"', "")
    return Response(
        content=row["content"], media_type=row["media_type"],
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + __import__("urllib.parse", fromlist=["quote"]).quote(safe_download_name),
                 "X-Content-SHA256": row["sha256"], "Cache-Control": "no-store"},
    )


@router.delete("/v1/files/{file_id}")
def delete_file(file_id: str, principal: dict = Depends(auth)):
    with connect() as db:
        cursor = db.execute("DELETE FROM file_library WHERE id=? AND owner_id=?",
                            (file_id, _owner(principal)))
    if cursor.rowcount == 0:
        raise HTTPException(404, "Файл не найден.")
    return {"status": "deleted", "id": file_id}


@router.get("/v1/files/{file_id}/extract")
def extract_file_text(file_id: str, principal: dict = Depends(auth)):
    """Return bounded offline text from an owned file, without model or code execution."""
    with connect() as db:
        row = db.execute(
            "SELECT filename, content, sha256 FROM file_library WHERE id=? AND owner_id=?",
            (file_id, _owner(principal)),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Файл не найден.")
    try:
        result = extract_stored_document_text(row["filename"], row["content"])
    except ValueError as exc:
        raise HTTPException(415, str(exc)) from exc
    return {
        "id": file_id,
        "filename": row["filename"],
        "sha256": row["sha256"],
        **result,
    }
