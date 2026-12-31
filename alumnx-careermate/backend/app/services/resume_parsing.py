import io
import zipfile

from docx import Document
from fastapi import HTTPException
from pypdf import PdfReader


MAX_DOCX_UNCOMPRESSED_BYTES = 40 * 1024 * 1024
MAX_DOCUMENT_PAGES = 250


def validate_resume_file(filename: str, content: bytes) -> None:
    if filename.lower().endswith(".pdf"):
        if not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="File content does not match a PDF document")
        return
    if not filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if (
                len(members) > 5000
                or sum(member.file_size for member in members) > MAX_DOCX_UNCOMPRESSED_BYTES
                or "[Content_Types].xml" not in archive.namelist()
                or "word/document.xml" not in archive.namelist()
            ):
                raise HTTPException(status_code=415, detail="File content does not match a safe DOCX document")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=415, detail="File content does not match a DOCX document") from exc


def extract_resume_text(filename: str, content: bytes) -> str:
    validate_resume_file(filename, content)
    try:
        if filename.lower().endswith(".pdf"):
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise HTTPException(status_code=422, detail="Encrypted PDFs are not supported")
            if len(reader.pages) > MAX_DOCUMENT_PAGES:
                raise HTTPException(status_code=413, detail="Resume exceeds the 250-page limit")
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if filename.lower().endswith(".docx"):
            document = Document(io.BytesIO(content))
            paragraphs = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    paragraphs.append(" | ".join(cell.text for cell in row.cells))
            return "\n".join(paragraphs)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="Could not parse the uploaded file as a valid PDF or DOCX resume",
        ) from exc
    raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported")
