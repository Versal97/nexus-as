"""Safe, bounded text extraction for CSV, XLSX and PPTX uploads."""
import csv
import io
import re
import zipfile
import zlib
from xml.etree import ElementTree

MAX_EXTRACTED_CHARS = 100_000
MAX_ARCHIVE_ENTRIES = 1_000
MAX_ARCHIVE_EXPANDED_BYTES = 80 * 1024 * 1024
MAX_XML_MEMBER_BYTES = 6 * 1024 * 1024
MAX_COMPRESSION_RATIO = 500


def _bounded_zip(content: bytes) -> zipfile.ZipFile:
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
        infos = archive.infolist()
        if len(infos) > MAX_ARCHIVE_ENTRIES:
            archive.close()
            raise ValueError("В архиве слишком много элементов.")
        total = sum(item.file_size for item in infos)
        if total > MAX_ARCHIVE_EXPANDED_BYTES:
            archive.close()
            raise ValueError("Распакованный размер файла превышает безопасный предел.")
        for item in infos:
            if item.flag_bits & 0x1:
                archive.close()
                raise ValueError("Зашифрованные офисные файлы не поддерживаются.")
            if item.file_size > MAX_XML_MEMBER_BYTES and item.filename.endswith(".xml"):
                archive.close()
                raise ValueError("Внутренний XML-файл слишком большой.")
            if item.file_size and item.compress_size == 0:
                archive.close()
                raise ValueError("Некорректный архив офисного файла.")
            if item.compress_size and item.file_size / item.compress_size > MAX_COMPRESSION_RATIO:
                archive.close()
                raise ValueError("Слишком высокая степень сжатия архива.")
        return archive
    except zipfile.BadZipFile as exc:
        raise ValueError("Файл не является корректным офисным архивом.") from exc


def _read_xml(archive: zipfile.ZipFile, name: str):
    try:
        raw = archive.read(name)
    except KeyError as exc:
        raise ValueError("В офисном файле отсутствует обязательная часть: " + name) from exc
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        raise ValueError("Не удалось безопасно прочитать часть офисного файла.") from exc
    if len(raw) > MAX_XML_MEMBER_BYTES:
        raise ValueError("Внутренний XML-файл слишком большой.")
    upper = raw.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ValueError("XML с DTD и внешними сущностями не поддерживается.")
    try:
        return ElementTree.fromstring(raw)
    except ElementTree.ParseError as exc:
        raise ValueError("Не удалось прочитать структуру офисного файла.") from exc


def _clip(text: str) -> str:
    if len(text) > MAX_EXTRACTED_CHARS:
        raise ValueError("В файле больше 100 000 символов текста.")
    return text


def _extract_csv(content: bytes) -> str:
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV должен быть в кодировке UTF-8.") from exc
    try:
        dialect = csv.Sniffer().sniff(decoded[:8192], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = []
    try:
        for index, row in enumerate(csv.reader(io.StringIO(decoded, newline=""), dialect)):
            if index >= 10_000:
                raise ValueError("В CSV больше 10 000 строк.")
            rows.append(" | ".join(cell.strip() for cell in row))
            if sum(map(len, rows)) > MAX_EXTRACTED_CHARS:
                raise ValueError("В файле больше 100 000 символов текста.")
    except csv.Error as exc:
        raise ValueError("Не удалось прочитать CSV-таблицу.") from exc
    return _clip("\n".join(rows))


def _extract_xlsx(content: bytes) -> str:
    archive = _bounded_zip(content)
    try:
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = _read_xml(archive, "xl/sharedStrings.xml")
            shared = ["".join(node.itertext()) for node in root if node.tag.endswith("}si")]
        sheet_names = [
            name for name in archive.namelist()
            if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", name)
        ]
        sheet_names.sort(key=lambda name: int(re.search(r"sheet([0-9]+)", name).group(1)))
        if not sheet_names:
            raise ValueError("В XLSX не найдены листы таблицы.")
        output = []
        total_rows = 0
        for sheet_index, name in enumerate(sheet_names[:20], 1):
            root = _read_xml(archive, name)
            output.append("[Лист " + str(sheet_index) + "]")
            for row in root.iter():
                if not row.tag.endswith("}row"):
                    continue
                total_rows += 1
                if total_rows > 10_000:
                    raise ValueError("В таблице больше 10 000 строк.")
                values = []
                for cell in row:
                    if not cell.tag.endswith("}c"):
                        continue
                    cell_type = cell.attrib.get("t", "")
                    value_node = next((child for child in cell if child.tag.endswith("}v")), None)
                    value = value_node.text if value_node is not None and value_node.text else ""
                    if cell_type == "s" and value:
                        try:
                            value = shared[int(value)]
                        except (ValueError, IndexError):
                            raise ValueError("В XLSX повреждена таблица общих строк.")
                    elif cell_type == "inlineStr":
                        value = "".join(node.text or "" for node in cell.iter() if node.tag.endswith("}t"))
                    values.append(value)
                output.append(" | ".join(values))
                if sum(len(line) for line in output) > MAX_EXTRACTED_CHARS:
                    raise ValueError("В файле больше 100 000 символов текста.")
        return _clip("\n".join(output))
    finally:
        archive.close()


def _extract_pptx(content: bytes) -> str:
    archive = _bounded_zip(content)
    try:
        slide_names = [
            name for name in archive.namelist()
            if re.fullmatch(r"ppt/slides/slide[0-9]+\.xml", name)
        ]
        slide_names.sort(key=lambda name: int(re.search(r"slide([0-9]+)", name).group(1)))
        if not slide_names:
            raise ValueError("В PPTX не найдены слайды.")
        output = []
        for index, name in enumerate(slide_names[:100], 1):
            root = _read_xml(archive, name)
            texts = [
                node.text.strip()
                for node in root.iter()
                if node.tag.endswith("}t") and node.text and node.text.strip()
            ]
            if texts:
                output.append("[Слайд " + str(index) + "] " + " | ".join(texts))
            if sum(len(line) for line in output) > MAX_EXTRACTED_CHARS:
                raise ValueError("В файле больше 100 000 символов текста.")
        return _clip("\n".join(output))
    finally:
        archive.close()


def extract_tabular_or_presentation_text(extension: str, content: bytes) -> str:
    """Extract bounded text from supported non-PDF office formats."""
    if extension == "csv":
        return _extract_csv(content)
    if extension == "xlsx":
        return _extract_xlsx(content)
    if extension == "pptx":
        return _extract_pptx(content)
    raise ValueError("Формат файла не поддерживается.")

def _extract_docx(content: bytes) -> str:
    """Extract DOCX paragraph text using bounded, in-memory ZIP/XML reads."""
    archive = _bounded_zip(content)
    try:
        root = _read_xml(archive, "word/document.xml")
        paragraphs = [
            "".join(node.itertext()).strip()
            for node in root.iter()
            if node.tag.endswith("}p")
        ]
        return _clip("\n".join(value for value in paragraphs if value))
    finally:
        archive.close()


def extract_zip_archive(content: bytes) -> dict:
    """Read supported documents from ZIP in memory; never extract paths to disk."""
    archive = _bounded_zip(content)
    try:
        infos = [item for item in archive.infolist() if not item.is_dir()]
        if len(infos) > 100:
            raise ValueError("В ZIP больше 100 файлов.")
        text_parts = []
        pdf_files = []
        supported_count = 0
        total_pdf_bytes = 0
        seen_names = set()
        for item in infos:
            raw_name = item.filename.replace("\\", "/")
            parts = raw_name.split("/")
            if raw_name.startswith("/") or any(part in {"", ".", ".."} for part in parts):
                raise ValueError("В ZIP обнаружен небезопасный путь к файлу.")
            mode = (item.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise ValueError("ZIP с символическими ссылками не поддерживается.")
            if raw_name in seen_names:
                raise ValueError("В ZIP обнаружены повторяющиеся имена файлов.")
            seen_names.add(raw_name)
            extension = raw_name.rsplit(".", 1)[-1].lower() if "." in raw_name else ""
            if extension == "zip":
                raise ValueError("Вложенные ZIP-архивы пока не поддерживаются; распакуй их отдельно.")
            if extension not in {"pdf", "docx", "txt", "md", "csv", "xlsx", "pptx"}:
                continue
            supported_count += 1
            if supported_count > 25:
                raise ValueError("В одном ZIP можно анализировать не более 25 документов.")
            if item.file_size > 20 * 1024 * 1024:
                raise ValueError("Один из документов в ZIP больше 20 МБ.")
            try:
                payload = archive.read(item)
            except (OSError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
                raise ValueError("Не удалось безопасно прочитать файл из ZIP.") from exc
            display_name = raw_name[:180]
            if extension == "pdf":
                if not payload.startswith(b"%PDF-"):
                    raise ValueError("PDF внутри ZIP имеет неверную структуру: " + display_name)
                total_pdf_bytes += len(payload)
                if total_pdf_bytes > 20 * 1024 * 1024:
                    raise ValueError("Общий размер PDF-файлов внутри ZIP превышает 20 МБ.")
                pdf_files.append((display_name, payload))
                continue
            if extension in {"docx", "xlsx", "pptx"}:
                extracted = _extract_docx(payload) if extension == "docx" else extract_tabular_or_presentation_text(extension, payload)
            elif extension == "csv":
                extracted = _extract_csv(payload)
            else:
                try:
                    extracted = payload.decode("utf-8-sig")
                except UnicodeDecodeError as exc:
                    raise ValueError("Текстовый файл внутри ZIP должен быть в кодировке UTF-8: " + display_name) from exc
            if extracted.strip():
                text_parts.append("[Файл: " + display_name + "]\n" + extracted)
            if sum(len(part) for part in text_parts) > MAX_EXTRACTED_CHARS:
                raise ValueError("Общий объём извлечённого текста из ZIP превышает 100 000 символов.")
        if not supported_count:
            raise ValueError("В ZIP не найдено поддерживаемых документов (PDF, DOCX, TXT, MD, CSV, XLSX, PPTX).")
        if not text_parts and not pdf_files:
            raise ValueError("В ZIP нет содержимого для анализа.")
        return {"text": _clip("\n\n".join(text_parts)), "pdf_files": pdf_files, "files_count": supported_count}
    finally:
        archive.close()
