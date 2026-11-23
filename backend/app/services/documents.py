"""Upload validation, private storage, and the ingestion pipeline (extract -> chunk -> embed -> store)."""

import io
import logging
import uuid
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.ai.chunking import chunk_pages, normalize_text
from app.ai.embeddings import get_embedder
from app.config import get_settings
from app.database import SessionLocal
from app.models import Document, DocumentChunk, StoredFile

log = logging.getLogger(__name__)

ALLOWED = {
    "application/pdf": ".pdf",
    "text/plain": ".txt",
    "text/markdown": ".md",
}
MAX_PDF_PAGES = 500


class UploadError(ValueError):
    pass


def sniff_type(data: bytes, filename: str) -> str:
    """Decide the real content type from bytes, not the client's claim."""
    if data[:5] == b"%PDF-":
        return "application/pdf"
    try:
        data[:65536].decode("utf-8")
    except UnicodeDecodeError as e:
        raise UploadError("Only PDF and UTF-8 text files are supported.") from e
    if b"\x00" in data[:65536]:
        raise UploadError("Binary files are not supported.")
    return "text/markdown" if filename.lower().endswith(".md") else "text/plain"


def _use_db() -> bool:
    return get_settings().storage_backend == "db"


def storage_root() -> Path:
    p = Path(get_settings().storage_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_file(data: bytes, content_type: str) -> str:
    key = f"{uuid.uuid4().hex}{ALLOWED[content_type]}"
    if _use_db():
        db = SessionLocal()
        try:
            db.add(StoredFile(key=key, data=data))
            db.commit()
        finally:
            db.close()
    else:
        (storage_root() / key).write_bytes(data)
    return key


def file_path(key: str) -> Path:
    # keys are server-generated; still guard against traversal
    p = (storage_root() / key).resolve()
    if storage_root().resolve() not in p.parents:
        raise UploadError("Invalid storage key")
    return p


def read_file(key: str) -> bytes:
    if _use_db():
        db = SessionLocal()
        try:
            row = db.get(StoredFile, key)
            if row is None:
                raise UploadError("Stored file is missing.")
            return row.data
        finally:
            db.close()
    return file_path(key).read_bytes()


def delete_file(key: str) -> None:
    try:
        if _use_db():
            db = SessionLocal()
            try:
                db.execute(delete(StoredFile).where(StoredFile.key == key))
                db.commit()
            finally:
                db.close()
        else:
            file_path(key).unlink(missing_ok=True)
    except (OSError, UploadError):
        log.warning("Could not delete stored file %s", key)


def extract_pages(data: bytes, content_type: str) -> list[str]:
    if content_type == "application/pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UploadError("Encrypted PDFs are not supported.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise UploadError(f"PDF has more than {MAX_PDF_PAGES} pages.")
        return [page.extract_text() or "" for page in reader.pages]
    return [data.decode("utf-8", errors="replace")]


def ingest(db: Session, doc: Document) -> None:
    """Run the pipeline for one document inside the given session."""
    s = get_settings()
    doc.processing_status = "processing"
    doc.error_message = None
    db.commit()
    try:
        data = read_file(doc.file_url)
        pages = extract_pages(data, doc.content_type)
        text = normalize_text("\n\n".join(pages))
        if len(text) < 20:
            raise UploadError(
                "No extractable text found. Scanned/image-only PDFs are not supported yet."
            )
        chunks = chunk_pages(pages, s.chunk_size_chars, s.chunk_overlap_chars)
        embedder = get_embedder()
        vectors = embedder.embed_documents([c.content for c in chunks])

        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        for c, v in zip(chunks, vectors, strict=True):
            db.add(
                DocumentChunk(
                    document_id=doc.id, chunk_index=c.index, content=c.content, embedding_vector=v,
                    embedding_model=embedder.model_name, metadata_json=c.metadata,
                )
            )
        doc.extracted_text = text
        doc.page_count = len(pages)
        doc.processing_status = "completed"
        db.commit()
    except Exception as e:  # noqa: BLE001 - any failure must mark the document failed
        db.rollback()
        log.exception("Document %s failed processing", doc.id)
        doc = db.get(Document, doc.id)
        if doc is not None:
            doc.processing_status = "failed"
            doc.error_message = str(e) if isinstance(e, UploadError) else "Processing failed."
            db.commit()


def process_document_job(document_id: uuid.UUID) -> None:
    """Background task entry point: uses its own session."""
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if doc is not None:
            ingest(db, doc)
    finally:
        db.close()
