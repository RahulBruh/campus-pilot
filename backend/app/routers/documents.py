import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, Response, UploadFile, status
from fastapi.responses import FileResponse, Response as RawResponse
from sqlalchemy import func, select

from app.config import get_settings
from app.deps import DB, CurrentUser
from app.errors import bad_request, not_found
from app.models import DOC_TYPES, Document, DocumentChunk
from app.schemas.ai import DocumentDetail, DocumentOut, DocumentStatus
from app.services import access
from app.services import documents as doc_service

router = APIRouter(tags=["documents"])


def _chunk_counts(db, ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not ids:
        return {}
    rows = db.execute(
        select(DocumentChunk.document_id, func.count()).where(DocumentChunk.document_id.in_(ids)).group_by(
            DocumentChunk.document_id
        )
    ).all()
    return dict(rows)


@router.post("/courses/{course_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    course_id: uuid.UUID,
    db: DB,
    user: CurrentUser,
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form(max_length=255)] = None,
    type: Annotated[str, Form()] = "other",
) -> Document:
    course = access.get_course(db, user, course_id)
    if type not in DOC_TYPES:
        raise bad_request(f"type must be one of {', '.join(DOC_TYPES)}")
    max_bytes = get_settings().max_upload_bytes
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise bad_request(f"File exceeds {max_bytes // (1024 * 1024)} MB limit")
    if not data:
        raise bad_request("File is empty")
    filename = (file.filename or "upload").replace("\\", "/").rsplit("/", 1)[-1][:255]
    try:
        content_type = doc_service.sniff_type(data, filename)
    except doc_service.UploadError as e:
        raise bad_request(str(e)) from e

    key = doc_service.save_file(data, content_type)
    doc = Document(
        course_id=course.id, uploaded_by=user.id, type=type,
        title=(title or "").strip() or filename.rsplit(".", 1)[0], original_filename=filename,
        content_type=content_type, size_bytes=len(data), file_url=key, processing_status="pending",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    if get_settings().ingest_inline:
        doc_service.ingest(db, doc)
        db.refresh(doc)
    else:
        background.add_task(doc_service.process_document_job, doc.id)
    return doc


@router.get("/courses/{course_id}/documents", response_model=list[DocumentOut])
def list_documents(course_id: uuid.UUID, db: DB, user: CurrentUser) -> list[DocumentOut]:
    course = access.get_course(db, user, course_id)
    docs = db.scalars(select(Document).where(Document.course_id == course.id).order_by(Document.created_at.desc())).all()
    counts = _chunk_counts(db, [d.id for d in docs])
    out = []
    for d in docs:
        o = DocumentOut.model_validate(d)
        o.chunk_count = counts.get(d.id, 0)
        out.append(o)
    return out


@router.get("/documents", response_model=list[DocumentOut])
def list_all_documents(db: DB, user: CurrentUser) -> list[DocumentOut]:
    from app.models import Course

    docs = db.scalars(
        select(Document).join(Course).where(Course.user_id == user.id).order_by(Document.created_at.desc())
    ).all()
    counts = _chunk_counts(db, [d.id for d in docs])
    out = []
    for d in docs:
        o = DocumentOut.model_validate(d)
        o.chunk_count = counts.get(d.id, 0)
        out.append(o)
    return out


@router.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(document_id: uuid.UUID, db: DB, user: CurrentUser) -> DocumentDetail:
    d = access.get_document(db, user, document_id)
    out = DocumentDetail.model_validate(d)
    out.chunk_count = _chunk_counts(db, [d.id]).get(d.id, 0)
    out.preview_text = (d.extracted_text or "")[:5000] or None
    return out


@router.get("/documents/{document_id}/status", response_model=DocumentStatus)
def document_status(document_id: uuid.UUID, db: DB, user: CurrentUser) -> DocumentStatus:
    d = access.get_document(db, user, document_id)
    return DocumentStatus(id=d.id, processing_status=d.processing_status, error_message=d.error_message)


@router.get("/documents/{document_id}/file", response_model=None)
def download_document(document_id: uuid.UUID, db: DB, user: CurrentUser) -> FileResponse | RawResponse:
    d = access.get_document(db, user, document_id)
    if get_settings().storage_backend == "db":
        from urllib.parse import quote

        try:
            data = doc_service.read_file(d.file_url)
        except doc_service.UploadError:
            raise not_found("File") from None
        return RawResponse(
            data, media_type=d.content_type,
            headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(d.original_filename)}"},
        )
    return FileResponse(
        doc_service.file_path(d.file_url), media_type=d.content_type, filename=d.original_filename,
        content_disposition_type="inline",
    )


@router.post("/documents/{document_id}/reprocess", response_model=DocumentStatus)
def reprocess(document_id: uuid.UUID, db: DB, user: CurrentUser, background: BackgroundTasks) -> DocumentStatus:
    d = access.get_document(db, user, document_id)
    d.processing_status = "pending"
    d.error_message = None
    db.commit()
    if get_settings().ingest_inline:
        doc_service.ingest(db, d)
        return DocumentStatus(id=d.id, processing_status=d.processing_status, error_message=d.error_message)
    background.add_task(doc_service.process_document_job, d.id)
    return DocumentStatus(id=d.id, processing_status=d.processing_status, error_message=None)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    d = access.get_document(db, user, document_id)
    key = d.file_url
    db.delete(d)
    db.commit()
    doc_service.delete_file(key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
