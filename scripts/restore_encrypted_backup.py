#!/usr/bin/env python3
"""Verify and restore a VERSAL encrypted SQLite backup to a local file only.

This tool never connects to a production database. It authenticates the
ciphertext before decryption, then checks SQLite integrity before publishing
the restored file at the requested output path.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
from urllib.parse import quote


ITERATIONS = 200_000
HMAC_CONTEXT = b"VERSAL-BACKUP-HMAC-v1"
PASSPHRASE_ENV = "VERSAL_BACKUP_ENCRYPTION_KEY"


def _read_and_verify(ciphertext_path: Path, tag_path: Path, passphrase: str) -> bytes:
    ciphertext = ciphertext_path.read_bytes()
    if len(ciphertext) < 16 or ciphertext[:8] != b"Salted__":
        raise ValueError("Неизвестный формат зашифрованной копии.")

    supplied_tag = tag_path.read_text(encoding="ascii").strip().lower()
    if len(supplied_tag) != 64 or any(ch not in "0123456789abcdef" for ch in supplied_tag):
        raise ValueError("Файл подписи HMAC повреждён или имеет неверный формат.")

    salt = ciphertext[8:16]
    key = hashlib.pbkdf2_hmac(
        "sha256",
        passphrase.encode("utf-8"),
        HMAC_CONTEXT + salt,
        ITERATIONS,
        dklen=32,
    )
    expected_tag = hmac.new(key, ciphertext, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(supplied_tag, expected_tag):
        raise ValueError("Проверка подлинности резервной копии не пройдена.")
    return ciphertext


def _check_sqlite(path: Path) -> None:
    uri = "file:" + quote(str(path.resolve()), safe="/") + "?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as db:
            result = db.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.Error as exc:
        raise ValueError("Расшифрованный файл не является читаемой базой SQLite.") from exc
    if not result or result[0] != "ok":
        raise ValueError("Проверка целостности SQLite не пройдена.")


def restore_backup(ciphertext_path: Path, tag_path: Path, output_path: Path) -> Path:
    passphrase = os.environ.get(PASSPHRASE_ENV, "")
    if not passphrase:
        raise ValueError(f"Не задана переменная окружения {PASSPHRASE_ENV}.")
    if not ciphertext_path.is_file() or not tag_path.is_file():
        raise ValueError("Не найдены зашифрованная копия или файл HMAC.")
    if output_path.exists():
        raise FileExistsError("Файл назначения уже существует; он не будет перезаписан.")
    if not shutil.which("openssl"):
        raise RuntimeError("Для расшифровки требуется установленный OpenSSL.")

    # Keep the exact authenticated bytes: reopening the caller-controlled source
    # path after HMAC verification would create a time-of-check/time-of-use race.
    authenticated_ciphertext = _read_and_verify(ciphertext_path, tag_path, passphrase)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path: Path | None = None
    authenticated_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".versal-authenticated-backup-",
            suffix=".enc",
            dir=output_path.parent,
            delete=False,
        ) as authenticated:
            authenticated.write(authenticated_ciphertext)
            authenticated_path = Path(authenticated.name)

        with tempfile.NamedTemporaryFile(
            prefix=".versal-restore-",
            suffix=".sqlite3",
            dir=output_path.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)

        env = os.environ.copy()
        env[PASSPHRASE_ENV] = passphrase
        try:
            subprocess.run(
                [
                    "openssl", "enc", "-d", "-aes-256-cbc",
                    "-pbkdf2", "-iter", str(ITERATIONS), "-md", "sha256",
                    "-in", str(authenticated_path),
                    "-out", str(temporary_path),
                    "-pass", f"env:{PASSPHRASE_ENV}",
                ],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError("OpenSSL не смог расшифровать проверенную копию.") from exc

        _check_sqlite(temporary_path)
        # Hard-link publication is atomic and refuses to replace an existing file.
        os.link(temporary_path, output_path)
        return output_path
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        if authenticated_path is not None:
            authenticated_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Проверить HMAC и восстановить резервную копию VERSAL в локальный SQLite-файл."
    )
    parser.add_argument("encrypted_file", type=Path, help="Файл .sqlite3.enc")
    parser.add_argument("hmac_file", type=Path, help="Файл .sqlite3.enc.hmac")
    parser.add_argument("output_file", type=Path, help="Новый локальный .sqlite3; существующий файл не перезаписывается")
    args = parser.parse_args()
    try:
        restored = restore_backup(args.encrypted_file, args.hmac_file, args.output_file)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Ошибка восстановления: {exc}\n")
    print(f"Проверка HMAC: успешно")
    print(f"Проверка целостности SQLite: успешно")
    print(f"Локальная копия восстановлена: {restored}")
    print("Производственная база данных не изменялась.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
