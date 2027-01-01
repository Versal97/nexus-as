import os
import shutil
import subprocess
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.restore_encrypted_backup import (
    HMAC_ITERATIONS,
    expected_hmac,
    restore_backup,
)


class EncryptedBackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.source = self.root / "source.sqlite3"
        self.encrypted = self.root / "backup.sqlite3.enc"
        self.sidecar = self.root / "backup.sqlite3.enc.hmac"
        self.destination = self.root / "restored.sqlite3"
        with sqlite3.connect(self.source) as db:
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, content TEXT)")
            db.execute("INSERT INTO memories(content) VALUES ('restore-check')")

        self.key = "test-only-encryption-key"
        self.ciphertext = b"Salted__" + b"12345678" + b"test-ciphertext"
        self.encrypted.write_bytes(self.ciphertext)
        self.sidecar.write_text(expected_hmac(self.ciphertext, self.key) + "\n", encoding="ascii")

    def tearDown(self):
        self.directory.cleanup()

    def fake_openssl(self, command, **kwargs):
        output_path = Path(command[command.index("-out") + 1])
        shutil.copyfile(self.source, output_path)

    def test_valid_backup_is_restored_and_sqlite_integrity_is_checked(self):
        with patch("scripts.restore_encrypted_backup.subprocess.run", side_effect=self.fake_openssl):
            result = restore_backup(
                self.encrypted, self.sidecar, self.destination, self.key
            )

        self.assertEqual(result, self.destination)
        with sqlite3.connect(self.destination) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                db.execute("SELECT content FROM memories").fetchone()[0],
                "restore-check",
            )

    def test_real_openssl_encryption_and_restore_round_trip(self):
        openssl = shutil.which("openssl")
        if not openssl:
            self.skipTest("OpenSSL command is not installed")
        environment = os.environ.copy()
        environment["VERSAL_BACKUP_ENCRYPTION_KEY"] = self.key
        subprocess.run(
            [
                openssl,
                "enc",
                "-aes-256-cbc",
                "-salt",
                "-pbkdf2",
                "-iter",
                str(HMAC_ITERATIONS),
                "-md",
                "sha256",
                "-in",
                str(self.source),
                "-out",
                str(self.encrypted),
                "-pass",
                "env:VERSAL_BACKUP_ENCRYPTION_KEY",
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
        )
        ciphertext = self.encrypted.read_bytes()
        self.sidecar.write_text(
            expected_hmac(ciphertext, self.key) + "\\n", encoding="ascii"
        )

        restored = restore_backup(
            self.encrypted,
            self.sidecar,
            self.destination,
            self.key,
            openssl=openssl,
        )
        self.assertEqual(restored, self.destination)
        with sqlite3.connect(restored) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                db.execute("SELECT content FROM memories").fetchone()[0],
                "restore-check",
            )

    def test_tampered_ciphertext_is_rejected_before_decryption(self):
        self.encrypted.write_bytes(self.ciphertext + b"tampered")
        with patch("scripts.restore_encrypted_backup.subprocess.run") as decrypt:
            with self.assertRaisesRegex(ValueError, "подлинности"):
                restore_backup(
                    self.encrypted, self.sidecar, self.destination, self.key
                )
        decrypt.assert_not_called()
        self.assertFalse(self.destination.exists())

    def test_wrong_encryption_key_is_rejected_before_decryption(self):
        with patch("scripts.restore_encrypted_backup.subprocess.run") as decrypt:
            with self.assertRaisesRegex(ValueError, "подлинности"):
                restore_backup(
                    self.encrypted, self.sidecar, self.destination, "wrong-key"
                )
        decrypt.assert_not_called()

    def test_malformed_hmac_sidecar_is_rejected(self):
        self.sidecar.write_text("not-a-valid-tag\n", encoding="ascii")
        with patch("scripts.restore_encrypted_backup.subprocess.run") as decrypt:
            with self.assertRaisesRegex(ValueError, "неверный формат"):
                restore_backup(
                    self.encrypted, self.sidecar, self.destination, self.key
                )
        decrypt.assert_not_called()

    def test_existing_destination_is_never_overwritten(self):
        self.destination.write_text("keep-existing-file", encoding="utf-8")
        with patch("scripts.restore_encrypted_backup.subprocess.run") as decrypt:
            with self.assertRaises(FileExistsError):
                restore_backup(
                    self.encrypted, self.sidecar, self.destination, self.key
                )
        decrypt.assert_not_called()
        self.assertEqual(self.destination.read_text(encoding="utf-8"), "keep-existing-file")

    def test_invalid_decrypted_sqlite_is_not_published(self):
        def write_invalid_database(command, **kwargs):
            Path(command[command.index("-out") + 1]).write_text("not sqlite", encoding="utf-8")

        with patch(
            "scripts.restore_encrypted_backup.subprocess.run",
            side_effect=write_invalid_database,
        ):
            with self.assertRaisesRegex(ValueError, "SQLite"):
                restore_backup(
                    self.encrypted, self.sidecar, self.destination, self.key
                )
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
