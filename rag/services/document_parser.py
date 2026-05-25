"""Extract text from uploaded files (any common format, with plain-text fallback)."""

import csv
import io
import json
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

from django.conf import settings
from docx import Document as DocxDocument
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

# Block dangerous executable types only (all other extensions are accepted).
BLOCKED_EXTENSIONS = {
    ".exe",
    ".bat",
    ".cmd",
    ".com",
    ".msi",
    ".dll",
    ".scr",
    ".ps1",
    ".sh",
    ".bash",
    ".app",
    ".deb",
    ".rpm",
    ".dmg",
}


def _filename_from_upload(filename_or_file) -> str:
    if hasattr(filename_or_file, "name"):
        name = filename_or_file.name or ""
    else:
        name = str(filename_or_file)
    return Path(name).name


def get_extension(filename_or_file) -> str:
    name = _filename_from_upload(filename_or_file)
    return Path(name).suffix.lower()


def validate_upload(filename_or_file) -> str:
    """Ensure upload has a filename and is not a blocked executable type."""
    name = _filename_from_upload(filename_or_file)
    if not name:
        raise ValueError("Uploaded file has no filename.")
    ext = Path(name).suffix.lower()
    if ext in BLOCKED_EXTENSIONS:
        raise ValueError(f"File type '{ext}' is not allowed for security reasons.")
    return ext or ".unknown"


def get_file_type_label(filename_or_file) -> str:
    ext = get_extension(filename_or_file)
    return ext.lstrip(".") or "unknown"


def extract_text_from_upload(uploaded_file) -> str:
    """Read an uploaded file and return extracted text (best effort for any format)."""
    ext = validate_upload(uploaded_file)

    max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_BYTES", 10 * 1024 * 1024)
    size = getattr(uploaded_file, "size", None)
    if size is not None and size > max_bytes:
        raise ValueError(f"File too large. Maximum size is {max_bytes // (1024 * 1024)} MB.")

    extractors = _EXTRACTORS.get(ext)
    attempts: list[str] = []

    if extractors:
        for extractor in extractors:
            try:
                uploaded_file.seek(0)
                text = extractor(uploaded_file).strip()
                if text:
                    return text
            except Exception as exc:
                attempts.append(f"{extractor.__name__}: {exc}")

    # Universal fallback: try reading as plain text
    try:
        uploaded_file.seek(0)
        text = _extract_plain_text(uploaded_file).strip()
        if text:
            return text
    except Exception as exc:
        attempts.append(f"plain_text: {exc}")

    detail = "; ".join(attempts) if attempts else "no extractor available"
    raise ValueError(
        f"Could not extract readable text from this file ({ext or 'no extension'}). {detail}"
    )


# --- format-specific extractors -------------------------------------------------

def _extract_pdf(uploaded_file) -> str:
    uploaded_file.seek(0)
    reader = PdfReader(uploaded_file)
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _extract_docx(uploaded_file) -> str:
    uploaded_file.seek(0)
    doc = DocxDocument(uploaded_file)
    parts = []
    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n\n".join(parts)


def _extract_csv(uploaded_file) -> str:
    uploaded_file.seek(0)
    raw = uploaded_file.read()
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    reader = csv.reader(io.StringIO(text))
    lines = []
    for row in reader:
        if any(cell.strip() for cell in row):
            lines.append(" | ".join(cell.strip() for cell in row))
    return "\n".join(lines)


def _extract_xlsx(uploaded_file) -> str:
    uploaded_file.seek(0)
    workbook = load_workbook(uploaded_file, read_only=True, data_only=True)
    parts = []
    for sheet in workbook.worksheets:
        parts.append(f"## Sheet: {sheet.title}")
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
            if cells:
                parts.append(" | ".join(cells))
    workbook.close()
    return "\n".join(parts)


def _extract_pptx(uploaded_file) -> str:
    uploaded_file.seek(0)
    presentation = Presentation(uploaded_file)
    parts = []
    for slide_num, slide in enumerate(presentation.slides, start=1):
        slide_text = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                slide_text.append(shape.text.strip())
        if slide_text:
            parts.append(f"## Slide {slide_num}\n" + "\n".join(slide_text))
    return "\n\n".join(parts)


class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data):
        text = data.strip()
        if text:
            self.parts.append(text)


def _extract_html(uploaded_file) -> str:
    uploaded_file.seek(0)
    raw = uploaded_file.read()
    html = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    parser = _HTMLTextExtractor()
    parser.feed(html)
    return "\n".join(parser.parts)


def _extract_json(uploaded_file) -> str:
    uploaded_file.seek(0)
    raw = uploaded_file.read()
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    data = json.loads(text)
    return json.dumps(data, indent=2, ensure_ascii=False)


def _extract_xml(uploaded_file) -> str:
    uploaded_file.seek(0)
    raw = uploaded_file.read()
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    root = ET.fromstring(text)
    parts = [elem.strip() for elem in root.itertext() if elem.strip()]
    return "\n".join(parts)


def _extract_plain_text(uploaded_file) -> str:
    uploaded_file.seek(0)
    raw = uploaded_file.read()
    if not isinstance(raw, bytes):
        return str(raw)

    if _looks_binary(raw):
        raise ValueError("File appears to be binary (not readable as text).")

    for encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode file as text.")


def _looks_binary(raw: bytes, sample_size: int = 8192) -> bool:
    sample = raw[:sample_size]
    if not sample:
        return False
    if b"\x00" in sample:
        return True
    text_chars = sum(32 <= b <= 126 or b in (9, 10, 13) for b in sample)
    return text_chars / len(sample) < 0.7


_EXTRACTORS: dict[str, list] = {
    ".pdf": [_extract_pdf],
    ".docx": [_extract_docx],
    ".doc": [_extract_docx],  # best effort; true .doc may fail → plain-text fallback
    ".txt": [_extract_plain_text],
    ".text": [_extract_plain_text],
    ".md": [_extract_plain_text],
    ".markdown": [_extract_plain_text],
    ".log": [_extract_plain_text],
    ".ini": [_extract_plain_text],
    ".cfg": [_extract_plain_text],
    ".yaml": [_extract_plain_text],
    ".yml": [_extract_plain_text],
    ".csv": [_extract_csv],
    ".tsv": [_extract_csv],
    ".json": [_extract_json],
    ".xml": [_extract_xml],
    ".html": [_extract_html],
    ".htm": [_extract_html],
    ".xlsx": [_extract_xlsx],
    ".xlsm": [_extract_xlsx],
    ".pptx": [_extract_pptx],
}
