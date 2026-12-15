import re
import uuid
from pathlib import Path

from werkzeug.utils import secure_filename

MIN_TEXT_CHARS = 30


class PDFError(Exception):
    pass


def _extract_with_fitz(path):
    import fitz

    with fitz.open(path) as doc:
        if doc.needs_pass:
            raise PDFError("This PDF is password protected. Remove the password and upload it again.")
        pages = [page.get_text("text") for page in doc]
    return pages


def _extract_with_pypdf(path):
    from pypdf import PdfReader

    reader = PdfReader(path)
    if reader.is_encrypted:
        raise PDFError("This PDF is password protected. Remove the password and upload it again.")
    return [(page.extract_text() or "") for page in reader.pages]


def extract_text(path):
    try:
        try:
            pages = _extract_with_fitz(path)
        except ImportError:
            pages = _extract_with_pypdf(path)
    except PDFError:
        raise
    except ImportError:
        raise PDFError("PyMuPDF is not installed. Run: pip install -r requirements.txt")
    except Exception:
        raise PDFError("This file could not be read as a PDF. It may be corrupted.")
    text = "\n\n".join(p.strip() for p in pages if p.strip())
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text, len(pages)


def validate_upload(file_storage, max_mb):
    if file_storage is None or not file_storage.filename:
        raise PDFError("Please choose a PDF file to upload.")
    name = secure_filename(file_storage.filename)
    if not name.lower().endswith(".pdf"):
        raise PDFError("Only PDF files are allowed.")
    head = file_storage.stream.read(5)
    file_storage.stream.seek(0)
    if head != b"%PDF-":
        raise PDFError("This file is not a valid PDF.")
    file_storage.stream.seek(0, 2)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size == 0:
        raise PDFError("The uploaded file is empty.")
    if size > max_mb * 1024 * 1024:
        raise PDFError(f"The file is larger than the {max_mb} MB limit.")
    return name


def save_pdf(file_storage, upload_dir, max_mb):
    name = validate_upload(file_storage, max_mb)
    upload_dir = Path(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}.pdf"
    path = upload_dir / stored
    file_storage.save(path)
    try:
        text, pages = extract_text(str(path))
        if len(text) < MIN_TEXT_CHARS:
            raise PDFError(
                "No readable text was found. This looks like a scanned or image-only PDF, "
                "which needs OCR and is not supported. Try a PDF with selectable text."
            )
    except PDFError:
        path.unlink(missing_ok=True)
        raise
    return {"original_name": name, "stored_name": stored, "pages": pages, "text": text}


def delete_file(upload_dir, stored_name):
    if re.fullmatch(r"[0-9a-f]{32}\.pdf", stored_name or ""):
        (Path(upload_dir) / stored_name).unlink(missing_ok=True)


def relevant_excerpt(text, question, limit=12000):
    if len(text) <= limit:
        return text
    words = {w for w in re.findall(r"[a-zA-Z]{4,}", question.lower())}
    chunks = [text[i : i + 1500] for i in range(0, len(text), 1500)]
    scored = []
    for index, chunk in enumerate(chunks):
        lower = chunk.lower()
        scored.append((sum(lower.count(w) for w in words), -index, index))
    best = sorted(scored, reverse=True)[: max(1, limit // 1500)]
    picked = sorted(i for _, _, i in best)
    return "\n...\n".join(chunks[i] for i in picked)
