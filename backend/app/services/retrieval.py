"""Authorized semantic retrieval over document chunks (pgvector cosine distance)."""

import uuid
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.embeddings import get_embedder
from app.config import get_settings
from app.models import Course, Document, DocumentChunk, User


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    course_id: str
    course_code: str
    chunk_index: int
    content: str
    score: float  # cosine similarity, 0..1
    page_start: int | None
    page_end: int | None

    def to_dict(self) -> dict:
        return asdict(self)


def search(
    db: Session,
    user: User,
    query: str,
    *,
    course_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
    k: int | None = None,
    min_score: float = 0.0,
) -> list[RetrievedChunk]:
    """Authorization is enforced in SQL: only chunks of completed documents in the user's own courses."""
    k = k or get_settings().retrieval_top_k
    qvec = get_embedder().embed_query(query)
    distance = DocumentChunk.embedding_vector.cosine_distance(qvec)
    stmt = (
        select(DocumentChunk, Document.title, Course.id, Course.code, distance.label("distance"))
        .join(Document, DocumentChunk.document_id == Document.id)
        .join(Course, Document.course_id == Course.id)
        .where(Course.user_id == user.id, Document.processing_status == "completed")
        .order_by(distance)
        .limit(k)
    )
    if course_id:
        stmt = stmt.where(Course.id == course_id)
    if document_id:
        stmt = stmt.where(Document.id == document_id)

    out = []
    for chunk, title, cid, code, dist in db.execute(stmt):
        score = max(0.0, 1.0 - float(dist))
        if score < min_score:
            continue
        meta = chunk.metadata_json or {}
        out.append(
            RetrievedChunk(
                chunk_id=str(chunk.id), document_id=str(chunk.document_id), document_title=title,
                course_id=str(cid), course_code=code, chunk_index=chunk.chunk_index, content=chunk.content,
                score=round(score, 4), page_start=meta.get("page_start"), page_end=meta.get("page_end"),
            )
        )
    return out


def material_for(
    db: Session, user: User, *, course_id: uuid.UUID, document_id: uuid.UUID | None, topic: str | None,
    max_chars: int = 24000,
) -> tuple[str, list[RetrievedChunk]]:
    """Gather study material for generation: topic-relevant chunks, or the document's leading chunks."""
    if topic:
        chunks = search(db, user, topic, course_id=course_id, document_id=document_id, k=12)
    else:
        stmt = (
            select(DocumentChunk)
            .join(Document)
            .join(Course)
            .where(Course.user_id == user.id, Course.id == course_id, Document.processing_status == "completed")
            .order_by(Document.created_at, DocumentChunk.chunk_index)
            .limit(40)
        )
        if document_id:
            stmt = stmt.where(Document.id == document_id)
        rows = db.scalars(stmt).all()
        chunks = [
            RetrievedChunk(
                chunk_id=str(c.id), document_id=str(c.document_id), document_title=c.document.title,
                course_id=str(course_id), course_code="", chunk_index=c.chunk_index, content=c.content, score=1.0,
                page_start=(c.metadata_json or {}).get("page_start"), page_end=(c.metadata_json or {}).get("page_end"),
            )
            for c in rows
        ]
    material, used = [], []
    total = 0
    for c in chunks:
        if total + len(c.content) > max_chars:
            break
        material.append(c.content)
        used.append(c)
        total += len(c.content)
    return "\n\n---\n\n".join(material), used
