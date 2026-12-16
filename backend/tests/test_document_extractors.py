import io
import zipfile
import unittest

from backend.app.document_extractors import extract_tabular_or_presentation_text, extract_zip_archive


def make_archive(entries):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in entries.items():
            archive.writestr(name, value)
    return output.getvalue()


class DocumentExtractorTests(unittest.TestCase):
    def test_csv_extracts_delimited_rows(self):
        result = extract_tabular_or_presentation_text("csv", "name;age\nAda;36\n".encode())
        self.assertIn("Ada", result)
        self.assertIn("36", result)

    def test_xlsx_extracts_shared_strings_and_values(self):
        content = make_archive({
            "xl/sharedStrings.xml": '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Revenue</t></si></sst>',
            "xl/worksheets/sheet1.xml": '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>250</v></c></row></sheetData></worksheet>',
        })
        result = extract_tabular_or_presentation_text("xlsx", content)
        self.assertIn("Revenue", result)
        self.assertIn("250", result)

    def test_pptx_extracts_slide_text(self):
        content = make_archive({
            "ppt/slides/slide1.xml": '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>Quarterly plan</a:t><a:t>Growth</a:t></p:sld>'
        })
        result = extract_tabular_or_presentation_text("pptx", content)
        self.assertIn("Quarterly plan", result)
        self.assertIn("Growth", result)

    def test_rejects_malformed_office_archive(self):
        with self.assertRaises(ValueError):
            extract_tabular_or_presentation_text("xlsx", b"not a zip")

    def test_rejects_csv_over_text_limit(self):
        with self.assertRaises(ValueError):
            extract_tabular_or_presentation_text("csv", ("x" * 100001).encode())

    def test_zip_extracts_multiple_supported_text_documents(self):
        content = make_archive({
            "folder/notes.txt": "Important note",
            "data.csv": "name,score\nAda,98\\n",
        })
        result = extract_zip_archive(content)
        self.assertEqual(result["files_count"], 2)
        self.assertIn("Important note", result["text"])
        self.assertIn("Ada", result["text"])
        self.assertEqual(result["pdf_files"], [])

    def test_zip_rejects_nested_archives(self):
        content = make_archive({"inner.zip": b"PK\x03\x04"})
        with self.assertRaisesRegex(ValueError, "Вложенные ZIP"):
            extract_zip_archive(content)

    def test_zip_rejects_path_traversal(self):
        content = make_archive({"../outside.txt": "no"})
        with self.assertRaises(ValueError):
            extract_zip_archive(content)

    def test_zip_preserves_pdf_for_model_analysis(self):
        content = make_archive({"report.pdf": b"%PDF-1.7\nbody"})
        result = extract_zip_archive(content)
        self.assertEqual(result["files_count"], 1)
        self.assertEqual(result["pdf_files"][0][0], "report.pdf")
        self.assertTrue(result["pdf_files"][0][1].startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
