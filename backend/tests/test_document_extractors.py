import io
import zipfile
import unittest
from unittest.mock import patch

from backend.app.document_extractors import extract_tabular_or_presentation_text, extract_zip_members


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

    def test_docx_extracts_paragraph_text_with_bounded_archive_reader(self):
        content = make_archive({
            "word/document.xml": '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>VERSAL report</w:t></w:r></w:p><w:p><w:r><w:t>Second paragraph</w:t></w:r></w:p></w:body></w:document>'
        })
        from backend.app.document_extractors import extract_docx_text
        result = extract_docx_text(content)
        self.assertIn("VERSAL report", result)
        self.assertIn("Second paragraph", result)

    def test_docx_rejects_xml_entities(self):
        content = make_archive({
            "word/document.xml": '<!DOCTYPE x [<!ENTITY e "unsafe">]><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>&e;</w:t></w:r></w:p></w:body></w:document>'
        })
        from backend.app.document_extractors import extract_docx_text
        with self.assertRaises(ValueError):
            extract_docx_text(content)

    def test_rejects_malformed_office_archive(self):
        with self.assertRaises(ValueError):
            extract_tabular_or_presentation_text("xlsx", b"not a zip")

    def test_rejects_csv_over_text_limit(self):
        with self.assertRaises(ValueError):
            extract_tabular_or_presentation_text("csv", ("x" * 100001).encode())


    def test_zip_returns_supported_documents_without_extracting_to_disk(self):
        content = make_archive({"docs/readme.txt": "Hello VERSAL", "data/table.csv": "a,b\\n1,2"})
        members = extract_zip_members(content)
        self.assertEqual([item[0] for item in members], ["docs/readme.txt", "data/table.csv"])
        self.assertEqual(members[0][1], "txt")
        self.assertEqual(members[0][2], b"Hello VERSAL")

    def test_zip_rejects_path_traversal(self):
        content = make_archive({"../outside.txt": "not safe"})
        with self.assertRaises(ValueError):
            extract_zip_members(content)

    def test_zip_accepts_up_to_one_hundred_supported_files(self):
        content = make_archive({
            f"docs/report-{index:03d}.txt": f"Document {index}"
            for index in range(100)
        })
        members = extract_zip_members(content)
        self.assertEqual(len(members), 100)
        self.assertEqual(members[-1][0], "docs/report-099.txt")

    def test_zip_rejects_more_than_one_hundred_supported_files(self):
        content = make_archive({
            f"docs/report-{index:03d}.txt": f"Document {index}"
            for index in range(101)
        })
        with self.assertRaisesRegex(ValueError, "не более 100"):
            extract_zip_members(content)

    def test_zip_limits_total_expansion_of_nested_office_archives(self):
        import backend.app.document_extractors as extractors
        nested_one = make_archive({"payload.bin": "a" * 60})
        nested_two = make_archive({"payload.bin": "b" * 60})
        outer = make_archive({"one.docx": nested_one, "two.xlsx": nested_two})
        with patch.object(
            extractors, "MAX_NESTED_ARCHIVE_EXPANDED_BYTES", 100
        ):
            with self.assertRaisesRegex(ValueError, "вложенных офисных архивов"):
                extract_zip_members(outer)

    def test_zip_ignores_unsupported_entries_but_requires_supported_file(self):
        content = make_archive({"notes.exe": "binary"})
        with self.assertRaises(ValueError):
            extract_zip_members(content)


if __name__ == "__main__":
    unittest.main()
