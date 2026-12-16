import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[2]


class FrontendFileAttachmentContractTests(unittest.TestCase):
    def test_chat_composer_exposes_document_picker(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="attachFile"', html)
        self.assertIn('id="chatFileInput"', html)
        self.assertIn('.pdf,.docx,.txt,.md', html)

    def test_chat_uploads_document_through_authenticated_analysis_endpoint(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("server+'/v1/documents/analyze'", app)
        self.assertIn("'Authorization':'Bearer '+token", app)
        self.assertIn("form.append('file',attachedFile,attachedFile.name)", app)
        self.assertIn("message:chatMessage", app)
        self.assertIn("clearAttachedFile()", app)

    def test_server_enforces_forty_megabyte_limit(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("MAX_DOCUMENT_BYTES = 40 * 1024 * 1024", main)
        self.assertIn('"Файл больше 40 МБ."', main)

    def test_client_enforces_supported_extensions_and_forty_megabyte_limit(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("['pdf','docx','txt','md']", app)
        self.assertIn("attachedFile.size>40*1024*1024", app)
        self.assertIn("Файл больше 40 МБ", app)


if __name__ == "__main__":
    unittest.main()
