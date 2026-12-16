import sqlite3
import unittest
from unittest.mock import patch

from backend.app import file_library


class FileLibraryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.connect_patch = patch.object(file_library, "connect", return_value=self.db)
        self.connect_patch.start()
        file_library.init_file_library_db()

    def tearDown(self):
        self.connect_patch.stop()
        self.db.close()

    def test_saves_and_deduplicates_session_file(self):
        principal = {"type": "user", "user_id": "user-1"}
        first = file_library.save_file_record(principal, "session-1", "docs/report.txt", b"VERSAL")
        second = file_library.save_file_record(principal, "session-1", "docs/report.txt", b"VERSAL")
        self.assertEqual(first["id"], second["id"])
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        row = self.db.execute("SELECT filename, content FROM file_library").fetchone()
        self.assertEqual(row["filename"], "docs/report.txt")
        self.assertEqual(row["content"], b"VERSAL")

    def test_files_are_isolated_by_owner(self):
        saved = file_library.save_file_record({"user_id": "owner-a"}, "session-1", "a.txt", b"private")
        row = self.db.execute(
            "SELECT id FROM file_library WHERE id=? AND owner_id=?",
            (saved["id"], "owner-b"),
        ).fetchone()
        self.assertIsNone(row)

    def test_rejects_path_traversal(self):
        with self.assertRaises(Exception):
            file_library.save_file_record({"user_id": "user-1"}, "session-1", "../secret.txt", b"x")

    def test_rejects_empty_or_oversized_content(self):
        with self.assertRaises(Exception):
            file_library.save_file_record({"user_id": "user-1"}, "session-1", "empty.txt", b"")
        with self.assertRaises(Exception):
            file_library.save_file_record(
                {"user_id": "user-1"}, "session-1", "large.bin",
                b"x" * (file_library.MAX_FILE_BYTES + 1),
            )


if __name__ == "__main__":
    unittest.main()
