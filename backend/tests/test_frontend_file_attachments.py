import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[2]


class FrontendFileAttachmentContractTests(unittest.TestCase):
    def test_voice_transcription_sends_the_active_signed_session(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        voice_route = app[app.index("async function startVoiceCapture()"):app.index("function setVoiceStatus")]
        self.assertIn("form.append('file',audioBlob,'voice.'+extension)", voice_route)
        self.assertIn("form.append('session_id',sessionId)", voice_route)

    def test_chat_composer_exposes_document_picker(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="attachFile"', html)
        self.assertIn('id="chatFileInput"', html)
        self.assertIn('.pdf,.docx,.txt,.md,.csv,.xlsx,.pptx,.zip', html)

    def test_chat_uploads_original_document_in_authenticated_chat_request(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("server+'/v1/chat'", app)
        self.assertIn("'Authorization':'Bearer '+token", app)
        self.assertIn("multipart.append('payload',JSON.stringify(chatPayload))", app)
        self.assertIn("multipart.append('files',file,file.name)", app)
        self.assertIn("message:chatMessage", app)
        self.assertIn("clearAttachedFile()", app)

    def test_files_are_attached_to_one_chat_message(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="chatFileInput" type="file" multiple', html)
        self.assertNotIn('id="analyzeDocument"', html)
        self.assertIn("const attachedFiles=Array.from(chatFileInput?.files||[])", app)
        self.assertIn("attachedFiles.length>5", app)
        self.assertIn("multipart.append('payload',JSON.stringify(chatPayload))", app)
        self.assertIn("const filesToSend=[...attachedFiles]", app)
        self.assertIn("filesToSend.forEach(file=>multipart.append('files',file,file.name))", app)
        self.assertIn("userBubble=bubble(message,'user')", app)


    def test_file_picker_opens_preview_workbench_automatically(self):
        module = (ROOT / "web" / "file-intelligence.js").read_text(encoding="utf-8")
        self.assertIn("panel.hidden=false", module)
        self.assertIn("if(!firstPreview)firstPreview=doc", module)
        self.assertIn("await showPreview(firstPreview)", module)
        self.assertIn("Открыть PDF отдельно", module)

    def test_chat_renders_selected_zip_as_attachment_and_confirms_contents_sent(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("message-file-attachment", app)
        self.assertIn("message-file-icon", app)
        self.assertIn("Архив и его содержимое отправляются…", app)
        self.assertIn("Оригинал передаётся в запросе чата", app)
        self.assertIn("multipart.append('files',file,file.name)", app)

    def test_zip_members_are_included_in_the_actual_chat_model_request(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        chat_route = main[main.index('@app.post("/v1/chat")'):main.index('@app.get("/v1/history/search"')]
        self.assertIn('extension == "zip"', chat_route)
        self.assertIn('"type": "input_file"', chat_route)
        self.assertIn('"file_data": "data:application/pdf;base64,"', chat_route)
        self.assertIn('"Содержимое файла из архива "', chat_route)
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("multipart.append('files',file,file.name)", app)

    def test_analysis_uploads_original_file_as_responses_input_file_and_cleans_up(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        analyzer = main[main.index('@app.post("/v1/documents/analyze"'):main.index('@app.get("/v1/history/search"')]
        self.assertIn('client.files.create(', analyzer)
        self.assertIn('purpose="user_data"', analyzer)
        self.assertIn('"type": "input_file", "file_id": uploaded_file.id', analyzer)
        self.assertIn('client.files.delete(uploaded_file.id)', analyzer)
        self.assertIn('finally:', analyzer)
        self.assertIn('"original_uploaded": extension != "zip"', analyzer)
        self.assertIn('extract_zip_members(content)', analyzer)


    def test_zip_archive_preview_and_single_member_extraction_routes_exist(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('/v1/documents/archive/preview', main)
        self.assertIn('/v1/documents/archive/extract', main)
        self.assertIn('extract_zip_members(content)', main)
        self.assertIn('Content-Disposition', main)
        module = (ROOT / "web" / "file-intelligence.js").read_text(encoding="utf-8")
        self.assertIn("previewZipDocument", module)
        self.assertIn("downloadArchiveMember", module)
        self.assertIn("Извлечь файл", module)
        self.assertIn("Просмотреть PDF", module)
        self.assertIn("previewArchiveMember", module)

    def test_server_enforces_forty_megabyte_limit(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("MAX_DOCUMENT_BYTES = 40 * 1024 * 1024", main)
        self.assertIn('"Файл больше 40 МБ."', main)

    def test_client_enforces_supported_extensions_and_forty_megabyte_limit(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("['pdf','docx','txt','md','csv','xlsx','pptx','zip']", app)
        self.assertIn("attachedFile.size>40*1024*1024", app)
        self.assertIn("больше 40 МБ.", app)

    def test_spreadsheet_and_presentation_extractors_are_integrated(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("extract_tabular_or_presentation_text", main)
        self.assertIn('{"csv", "xlsx", "pptx"}', main)
        extractor = (ROOT / "backend" / "app" / "document_extractors.py").read_text(encoding="utf-8")
        for marker in ("def _extract_csv", "def _extract_xlsx", "def _extract_pptx"):
            self.assertIn(marker, extractor)


    def test_zip_archives_are_enabled_with_safe_member_extraction(self):
        main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
        extractor = (ROOT / "backend" / "app" / "document_extractors.py").read_text(encoding="utf-8")
        self.assertIn('"zip"', main)
        self.assertIn("extract_zip_members", main)
        self.assertIn("extract_docx_text", extractor)
        self.assertIn("MAX_ZIP_FILES = 100", extractor)
        self.assertIn("MAX_ZIP_TOTAL_BYTES = 80 * 1024 * 1024", extractor)


if __name__ == "__main__":
    unittest.main()
