import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from app.ai.llm_client import LLMError
from app.deps import DB, AIQuota, CurrentUser
from app.errors import bad_request, service_unavailable
from app.models import ChatMessage, ChatSession
from app.schemas.ai import (
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionOut,
    GenerateRequest,
    QuizOut,
    SearchHit,
    SyllabusConfirmRequest,
    SyllabusConfirmResponse,
    SyllabusParseRequest,
    SyllabusProposal,
)
from app.schemas.ai import DeckOut
from app.services import access, rag, retrieval, study, syllabus

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/chat-sessions", response_model=ChatSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(body: ChatSessionCreate, db: DB, user: CurrentUser) -> ChatSession:
    if body.course_id:
        access.get_course(db, user, body.course_id)
    s = ChatSession(user_id=user.id, course_id=body.course_id, title=body.title or "New chat")
    db.add(s)
    db.commit()
    return s


@router.get("/chat-sessions", response_model=list[ChatSessionOut])
def list_sessions(db: DB, user: CurrentUser, q: str | None = Query(None, max_length=100)) -> list[ChatSession]:
    stmt = select(ChatSession).where(ChatSession.user_id == user.id)
    if q:
        stmt = stmt.where(ChatSession.title.ilike(f"%{q}%"))
    return list(db.scalars(stmt.order_by(ChatSession.created_at.desc()).limit(200)))


@router.get("/chat-sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def session_messages(session_id: uuid.UUID, db: DB, user: CurrentUser) -> list[ChatMessage]:
    return access.get_chat_session(db, user, session_id).messages


@router.delete("/chat-sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    db.delete(access.get_chat_session(db, user, session_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/chat", response_model=ChatResponse, dependencies=[AIQuota])
def chat(body: ChatRequest, db: DB, user: CurrentUser) -> ChatResponse:
    if body.session_id:
        session = access.get_chat_session(db, user, body.session_id)
    else:
        if body.course_id:
            access.get_course(db, user, body.course_id)
        session = ChatSession(user_id=user.id, course_id=body.course_id, title="New chat")
        db.add(session)
        db.flush()
    try:
        reply = rag.ask(db, user, session, body.message)
    except LLMError as e:
        db.rollback()
        raise service_unavailable(str(e)) from e
    user_msg = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.chat_session_id == session.id, ChatMessage.role == "user")
        .order_by(ChatMessage.created_at.desc())
    ).first()
    return ChatResponse(
        session=ChatSessionOut.model_validate(session),
        user_message=ChatMessageOut.model_validate(user_msg),
        message=ChatMessageOut.model_validate(reply),
    )


@router.get("/search", response_model=list[SearchHit])
def search(
    db: DB,
    user: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    course_id: uuid.UUID | None = None,
    k: Annotated[int, Query(ge=1, le=20)] = 6,
) -> list[SearchHit]:
    if course_id:
        access.get_course(db, user, course_id)
    return [SearchHit(**c.to_dict()) for c in retrieval.search(db, user, q, course_id=course_id, k=k)]


@router.post("/parse-syllabus", response_model=SyllabusProposal, dependencies=[AIQuota])
def parse_syllabus(body: SyllabusParseRequest, db: DB, user: CurrentUser) -> SyllabusProposal:
    doc = access.get_document(db, user, body.document_id)
    if doc.processing_status != "completed" or not doc.extracted_text:
        raise bad_request("Document has not finished processing yet")
    try:
        return syllabus.propose(db, doc.course, doc, body.timezone)
    except LLMError as e:
        raise service_unavailable(str(e)) from e


@router.post("/parse-syllabus/confirm", response_model=SyllabusConfirmResponse)
def confirm_syllabus(body: SyllabusConfirmRequest, db: DB, user: CurrentUser) -> SyllabusConfirmResponse:
    doc = access.get_document(db, user, body.document_id)
    return syllabus.confirm(db, doc.course, doc, body)


def _check_generate(db, user, body: GenerateRequest):
    course = access.get_course(db, user, body.course_id)
    if body.document_id:
        d = access.get_document(db, user, body.document_id)
        if d.course_id != course.id:
            raise bad_request("Document belongs to a different course")
    return course


@router.post("/generate-quiz", response_model=QuizOut, status_code=status.HTTP_201_CREATED, dependencies=[AIQuota])
def generate_quiz(body: GenerateRequest, db: DB, user: CurrentUser):
    course = _check_generate(db, user, body)
    try:
        return study.generate_quiz(db, user, course, body)
    except study.NoMaterialError as e:
        raise bad_request(str(e)) from e
    except LLMError as e:
        db.rollback()
        raise service_unavailable(str(e)) from e


@router.post("/generate-flashcards", response_model=DeckOut, status_code=status.HTTP_201_CREATED, dependencies=[AIQuota])
def generate_flashcards(body: GenerateRequest, db: DB, user: CurrentUser) -> DeckOut:
    course = _check_generate(db, user, body)
    try:
        deck = study.generate_deck(db, user, course, body)
    except study.NoMaterialError as e:
        raise bad_request(str(e)) from e
    except LLMError as e:
        db.rollback()
        raise service_unavailable(str(e)) from e
    out = DeckOut.model_validate(deck)
    out.card_count = out.due_count = len(deck.cards)
    return out
