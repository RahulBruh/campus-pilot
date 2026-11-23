"""Grounded chat: structured academic data + authorized document retrieval + citation mapping."""

import re
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.llm_client import get_llm
from app.config import get_settings
from app.models import ChatMessage, ChatSession, Course, User
from app.services import retrieval
from app.services.planning import grade_summary, list_user_assignments, overdue_assignments

HISTORY_TURNS = 6
CITATION_RE = re.compile(r"\[(\d{1,2})\]")


def academic_context(db: Session, user: User, course_id: uuid.UUID | None) -> str:
    """Compact, structured snapshot of the student's own records (source of truth for dates/grades)."""
    now = datetime.now(UTC)
    lines = [f"Current time (UTC): {now:%Y-%m-%d %H:%M}"]
    courses = db.scalars(select(Course).where(Course.user_id == user.id).order_by(Course.code)).all()
    lines.append("Courses: " + (", ".join(f"{c.code} ({c.name})" for c in courses) or "none"))
    overdue = overdue_assignments(db, user, now)
    upcoming = list_user_assignments(db, user, start=now, end=now + timedelta(days=21), course_id=course_id)
    if course_id:
        overdue = [a for a in overdue if a.course_id == course_id]

    def fmt(a):
        due = a.due_date.strftime("%a %b %d %H:%M UTC") if a.due_date else "no date"
        return f"- [{a.course.code}] {a.title} — due {due}, priority {a.priority}"

    lines.append("Overdue assignments:\n" + ("\n".join(map(fmt, overdue)) or "- none"))
    lines.append("Assignments due in the next 3 weeks:\n" + ("\n".join(map(fmt, upcoming)) or "- none"))
    if course_id:
        course = db.get(Course, course_id)
        if course:
            gs = grade_summary(db, course)
            if gs.current_percent is not None:
                lines.append(f"Current grade in {course.code}: {gs.current_percent}% ({gs.letter})")
    return "\n".join(lines)


def build_citations(answer: str, chunks: list[retrieval.RetrievedChunk]) -> list[dict]:
    """Keep only sources the answer actually cites, in citation order; never invent sources."""
    cited: list[int] = []
    for m in CITATION_RE.finditer(answer):
        n = int(m.group(1))
        if 1 <= n <= len(chunks) and n not in cited:
            cited.append(n)
    out = []
    for n in cited:
        c = chunks[n - 1]
        snippet = c.content if len(c.content) <= 600 else c.content[:600].rsplit(" ", 1)[0] + "…"
        out.append(
            {
                "n": n, "chunk_id": c.chunk_id, "document_id": c.document_id, "document_title": c.document_title,
                "course_code": c.course_code, "score": c.score, "snippet": snippet,
                "page_start": c.page_start, "page_end": c.page_end,
            }
        )
    return out


def strip_invalid_citations(answer: str, n_sources: int) -> str:
    return CITATION_RE.sub(lambda m: m.group(0) if 1 <= int(m.group(1)) <= n_sources else "", answer)


def ask(db: Session, user: User, session: ChatSession, question: str) -> ChatMessage:
    user_msg = ChatMessage(chat_session_id=session.id, role="user", content=question)
    db.add(user_msg)
    db.flush()

    chunks = retrieval.search(db, user, question, course_id=session.course_id, min_score=get_settings().retrieval_min_score)
    history = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.chat_session_id == session.id, ChatMessage.id != user_msg.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(HISTORY_TURNS * 2)
    ).all()[::-1]

    messages = [{"role": m.role, "content": m.content} for m in history]
    messages.append(
        {
            "role": "user",
            "content": prompts.rag_user_message(
                question, [c.to_dict() for c in chunks], academic_context(db, user, session.course_id)
            ),
        }
    )
    result = get_llm().complete(prompts.RAG_SYSTEM, messages, max_tokens=4000)
    answer = strip_invalid_citations(result.text, len(chunks))
    assistant = ChatMessage(
        chat_session_id=session.id,
        role="assistant",
        content=answer,
        citation_json=build_citations(answer, chunks),
        usage_json={**result.usage, "retrieved": len(chunks)},
    )
    db.add(assistant)
    if session.title == "New chat":
        session.title = question[:80] + ("…" if len(question) > 80 else "")
    db.commit()
    db.refresh(assistant)
    return assistant
