"""Safely verify and restore an encrypted VERSAL SQLite backup.

The script verifies the HMAC sidecar before invoking OpenSSL. It writes only to
a new local destination and refuses to overwrite an existing file.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import re
import sqlite3
import subprocess
import tempfile
from pathlib import Path

HMAC_ITERATIONS = 200_000
HMAC_DOMAIN = b"VERSAL-BACKUP-HMAC-v1"
HMAC_TAG_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def expected_hmac(ciphertext: bytes, encryption_key: str) -> str:
    """Calculate the backup authentication tag using the workflow's KDF."""
    if len(ciphertext) < 16 or ciphertext[:8] != b"Salted__":
        raise ValueError("Файл не похож на резервную копию OpenSSL.")
    salt = ciphertext[8:16]
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        encryption_key.encode("utf-8"),
        HMAC_DOMAIN + salt,
        HMAC_ITERATIONS,
        dklen=32,
    )
    return hmac.new(derived_key, ciphertext, hashlib.sha256).hexdigest()


def verify_backup(ciphertext: bytes, sidecar: bytes, encryption_key: str) -> None:
    """Reject missing, malformed, or mismatched HMAC data before decryption."""
    try:
        supplied_tag = sidecar.decode("ascii").strip()
    except UnicodeDecodeError as exc:
        raise ValueError("Файл подписи HMAC имеет неверный формат.") from exc
    if not HMAC_TAG_PATTERN.fullmatch(supplied_tag):
        raise ValueError("Файл подписи HMAC имеет неверный формат.")
    calculated_tag = expected_hmac(ciphertext, encryption_key)
    if not hmac.compare_digest(supplied_tag, calculated_tag):
        raise ValueError("Проверка подлинности резервной копии не пройдена.")


def _check_sqlite_integrity(path: Path) -> None:
    try:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            result = db.execute("PRAGMA integrity_check").fetchone()
        finally:
            db.close()
    except sqlite3.DatabaseError as exc:
        raise ValueError("Расшифрованный файл не является корректной базой SQLite.") from exc
    if not result or result[0] != "ok":
        raise ValueError("Проверка целостности SQLite не пройдена.")


def restore_backup(
    encrypted_path: str | Path,
    sidecar_path: str | Path,
    destination_path: str | Path,
    encryption_key: str,
    *,
    openssl: str = "openssl",
) -> Path:
    """Verify, decrypt, integrity-check, then atomically create a new local DB."""
    encrypted = Path(encrypted_path)
    sidecar = Path(sidecar_path)
    destination = Path(destination_path)

    if not encryption_key:
        raise ValueError("Не задан ключ расшифровки.")
    if not encrypted.is_file() or not sidecar.is_file():
        raise FileNotFoundError("Не найден файл резервной копии или подпись HMAC.")
    if destination.exists():
        raise FileExistsError("Файл назначения уже существует; перезапись запрещена.")
    if not destination.parent.is_dir():
        raise FileNotFoundError("Папка назначения не существует.")

    ciphertext = encrypted.read_bytes()
    verify_backup(ciphertext, sidecar.read_bytes(), encryption_key)

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        suffix=".restore-check",
        dir=destination.parent,
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        environment = os.environ.copy()
        environment["VERSAL_BACKUP_ENCRYPTION_KEY"] = encryption_key
        try:
            subprocess.run(
                [
                    openssl,
                    "enc",
                    "-d",
                    "-aes-256-cbc",
                    "-pbkdf2",
                    "-iter",
                    str(HMAC_ITERATIONS),
                    "-md",
                    "sha256",
                    "-in",
                    str(encrypted),
                    "-out",
                    str(temporary),
                    "-pass",
                    "env:VERSAL_BACKUP_ENCRYPTION_KEY",
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=environment,
            )
        except (OSError, subprocess.CalledProcessError):
            raise RuntimeError("Не удалось расшифровать резервную копию.") from None

        _check_sqlite_integrity(temporary)
        # A hard link creates the final name atomically and never overwrites it.
        os.link(temporary, destination)
        return destination
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Проверить HMAC и восстановить VERSAL backup в новый локальный SQLite-файл."
    )
    parser.add_argument("encrypted_backup", help="Путь к файлу .sqlite3.enc")
    parser.add_argument("hmac_sidecar", help="Путь к файлу .sqlite3.enc.hmac")
    parser.add_argument("destination", help="Новый путь для восстановленной базы SQLite")
    parser.add_argument(
        "--openssl",
        default="openssl",
        help="Путь к исполняемому файлу OpenSSL (по умолчанию: openssl)",
    )
    args = parser.parse_args()
    encryption_key = os.environ.get("VERSAL_BACKUP_ENCRYPTION_KEY", "")
    try:
        restored = restore_backup(
            args.encrypted_backup,
            args.hmac_sidecar,
            args.destination,
            encryption_key,
            openssl=args.openssl,
        )
    except (ValueError, FileNotFoundError, FileExistsError, RuntimeError, OSError) as exc:
        parser.exit(1, f"Ошибка восстановления: {exc}\n")
    print(f"Резервная копия проверена и восстановлена локально: {restored}")
    print("Production/Render не изменялись.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
