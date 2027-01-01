import hashlib
import hmac
import importlib.util
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "restore_encrypted_backup.py"
SPEC = importlib.util.spec_from_file_location("versal_restore_tool", SCRIPT)
RESTORE_TOOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RESTORE_TOOL)
KEY = "test-only-backup-passphrase"
ITERATIONS = 200_000
CONTEXT = b"VERSAL-BACKUP-HMAC-v1"


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required for restore integration tests")
class EncryptedBackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.sqlite3"
        self.encrypted = self.root / "backup.sqlite3.enc"
        self.tag = self.root / "backup.sqlite3.enc.hmac"
        self.output = self.root / "restored.sqlite3"
        with sqlite3.connect(self.source) as db:
            db.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, content TEXT)")
            db.execute("INSERT INTO memories(content) VALUES ('restore-test-record')")

        env = os.environ.copy()
        env["VERSAL_BACKUP_ENCRYPTION_KEY"] = KEY
        subprocess.run(
            [
                "openssl", "enc", "-aes-256-cbc", "-salt", "-pbkdf2",
                "-iter", str(ITERATIONS), "-md", "sha256",
                "-in", str(self.source), "-out", str(self.encrypted),
                "-pass", "env:VERSAL_BACKUP_ENCRYPTION_KEY",
            ],
            check=True, capture_output=True, env=env,
        )
        self._write_tag(KEY)

    def tearDown(self):
        self.temp.cleanup()

    def _write_tag(self, key):
        ciphertext = self.encrypted.read_bytes()
        salt = ciphertext[8:16]
        derived = hashlib.pbkdf2_hmac(
            "sha256", key.encode(), CONTEXT + salt, ITERATIONS, dklen=32
        )
        self.tag.write_text(
            hmac.new(derived, ciphertext, hashlib.sha256).hexdigest() + "\n",
            encoding="ascii",
        )

    def _run(self, key=KEY):
        env = os.environ.copy()
        env["VERSAL_BACKUP_ENCRYPTION_KEY"] = key
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.encrypted), str(self.tag), str(self.output)],
            capture_output=True, text=True, env=env, check=False,
        )

    def test_valid_backup_is_restored_and_integrity_checked(self):
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        with sqlite3.connect(self.output) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                db.execute("SELECT content FROM memories").fetchone()[0],
                "restore-test-record",
            )

    def test_tampered_ciphertext_is_rejected_before_output(self):
        damaged = bytearray(self.encrypted.read_bytes())
        damaged[-1] ^= 1
        self.encrypted.write_bytes(damaged)
        result = self._run()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("подлинности", result.stderr)
        self.assertFalse(self.output.exists())

    def test_wrong_key_is_rejected_before_decryption(self):
        result = self._run(key="wrong-test-key")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("подлинности", result.stderr)
        self.assertFalse(self.output.exists())

    def test_valid_hmac_but_invalid_sqlite_is_rejected(self):
        self.source.write_bytes(b"not-a-sqlite-database")
        env = os.environ.copy()
        env["VERSAL_BACKUP_ENCRYPTION_KEY"] = KEY
        subprocess.run(
            [
                "openssl", "enc", "-aes-256-cbc", "-salt", "-pbkdf2",
                "-iter", str(ITERATIONS), "-md", "sha256",
                "-in", str(self.source), "-out", str(self.encrypted),
                "-pass", "env:VERSAL_BACKUP_ENCRYPTION_KEY",
            ],
            check=True, capture_output=True, env=env,
        )
        self._write_tag(KEY)
        result = self._run()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SQLite", result.stderr)
        self.assertFalse(self.output.exists())

    def test_decryption_uses_exact_bytes_authenticated_before_source_replacement(self):
        authenticated_bytes = self.encrypted.read_bytes()

        def replace_source_after_authentication(_path, _tag_path, _passphrase):
            self.encrypted.write_bytes(b"replaced after authentication")
            return authenticated_bytes

        with patch.dict(os.environ, {"VERSAL_BACKUP_ENCRYPTION_KEY": KEY}):
            with patch.object(
                RESTORE_TOOL,
                "_read_and_verify",
                side_effect=replace_source_after_authentication,
            ):
                RESTORE_TOOL.restore_backup(self.encrypted, self.tag, self.output)

        with sqlite3.connect(self.output) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                db.execute("SELECT content FROM memories").fetchone()[0],
                "restore-test-record",
            )

    def test_existing_output_is_never_overwritten(self):
        self.output.write_text("keep-existing-file", encoding="utf-8")
        result = self._run()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "keep-existing-file")


if __name__ == "__main__":
    unittest.main()
