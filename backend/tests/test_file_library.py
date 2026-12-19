import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from backend.app import file_library
from fastapi import HTTPException
import io
import zipfile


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

    def test_concurrent_uploads_cannot_exceed_session_quota(self):
        # Use independent SQLite connections to reproduce concurrent web requests.
        self.connect_patch.stop()
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "quota.sqlite3")

            def connect_file():
                db = sqlite3.connect(path, timeout=10)
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA busy_timeout = 10000")
                return db

            with patch.object(file_library, "connect", side_effect=connect_file):
                file_library.init_file_library_db()
                barrier = Barrier(2)

                def upload(filename):
                    barrier.wait()
                    try:
                        return file_library.save_file_record(
                            {"user_id": "quota-owner"}, "quota-session",
                            filename, b"123456",
                        )
                    except HTTPException as exc:
                        return exc.status_code

                with patch.object(file_library, "MAX_SESSION_BYTES", 10):
                    with ThreadPoolExecutor(max_workers=2) as executor:
                        results = list(executor.map(upload, ["first.txt", "second.txt"]))

                self.assertEqual(sum(isinstance(item, dict) for item in results), 1)
                self.assertEqual(results.count(413), 1)
                with connect_file() as db:
                    usage = db.execute(
                        "SELECT COALESCE(SUM(file_size), 0) FROM file_library "
                        "WHERE owner_id=? AND session_id=?",
                        ("quota-owner", "quota-session"),
                    ).fetchone()[0]
                self.assertLessEqual(usage, 10)
        # Restore the in-memory connection patch for tearDown.
        self.connect_patch.start()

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

    def test_extracts_text_offline_without_provider(self):
        result = file_library.extract_stored_document_text("notes.txt", b"VERSAL offline document")
        self.assertEqual(result["text"], "VERSAL offline document")
        self.assertTrue(result["offline"])
        self.assertEqual(result["provider_requests"], 0)
        self.assertFalse(result["code_execution"])
        self.assertTrue(result["document_content_is_untrusted"])

    def test_extracts_docx_and_spreadsheet_offline(self):
        docx = io.BytesIO()
        with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "word/document.xml",
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>VERSAL DOCX</w:t></w:r></w:p></w:body></w:document>',
            )
        result = file_library.extract_stored_document_text("report.docx", docx.getvalue())
        self.assertIn("VERSAL DOCX", result["text"])

        sheet = io.BytesIO()
        with zipfile.ZipFile(sheet, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "xl/worksheets/sheet1.xml",
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>42</v></c></row></sheetData></worksheet>',
            )
        result = file_library.extract_stored_document_text("report.xlsx", sheet.getvalue())
        self.assertIn("42", result["text"])

    def test_zip_extraction_is_bounded_and_skips_pdf_with_notice(self):
        zipped = io.BytesIO()
        with zipfile.ZipFile(zipped, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("docs/notes.txt", "safe text")
            archive.writestr("docs/scan.pdf", "%PDF-1.7 placeholder")
        result = file_library.extract_stored_document_text("bundle.zip", zipped.getvalue())
        self.assertIn("safe text", result["text"])
        self.assertTrue(any(item.get("status") == "pdf_text_extraction_not_available" for item in result["files"]))

    def test_rejects_unsupported_and_invalid_text_formats(self):
        with self.assertRaises(ValueError):
            file_library.extract_stored_document_text("scan.pdf", b"%PDF-1.7")
        with self.assertRaises(ValueError):
            file_library.extract_stored_document_text("notes.txt", b"\xff")

    def test_extract_endpoint_is_owner_scoped(self):
        principal = {"type": "user", "user_id": "owner-a"}
        saved = file_library.save_file_record(principal, "session-1", "notes.txt", b"private text")
        result = file_library.extract_file_text(saved["id"], principal)
        self.assertEqual(result["text"], "private text")
        with self.assertRaises(HTTPException) as raised:
            file_library.extract_file_text(saved["id"], {"type": "user", "user_id": "owner-b"})
        self.assertEqual(raised.exception.status_code, 404)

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
