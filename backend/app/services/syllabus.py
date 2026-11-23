"""Syllabus extraction -> validated proposal -> explicit confirmation import."""

from datetime import UTC, date, datetime, time
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.llm_client import get_llm
from app.models import Assignment, Course, Document, GradeCategory
from app.schemas.ai import (
    ProposedAssignment,
    ProposedCategory,
    SyllabusConfirmRequest,
    SyllabusConfirmResponse,
    SyllabusExtraction,
    SyllabusProposal,
)

MAX_SYLLABUS_CHARS = 60000
KIND_PRIORITY = {"exam": "high", "project": "high", "paper": "high", "quiz": "medium", "presentation": "medium"}


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def parse_due(value: str | None, tz: ZoneInfo, term_start: date | None, term_end: date | None) -> tuple[datetime | None, list[str]]:
    """Strict ISO parsing. Date-only values become 23:59 local. Unparseable -> None + warning (never guessed)."""
    warnings: list[str] = []
    if not value:
        return None, warnings
    try:
        if len(value) == 10:
            d = date.fromisoformat(value)
            dt = datetime.combine(d, time(23, 59), tz)
        else:
            dt = datetime.fromisoformat(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=tz)
    except ValueError:
        return None, [f"Unrecognized date '{value}' — please set it manually."]
    if term_start and term_end and not (term_start <= dt.date() <= term_end):
        warnings.append("Date falls outside the course term dates — double-check the year.")
    return dt, warnings


def _day(d: datetime | None) -> date | None:
    return d.astimezone(UTC).date() if d else None


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def propose(db: Session, course: Course, doc: Document, timezone: str) -> SyllabusProposal:
    text = (doc.extracted_text or "")[:MAX_SYLLABUS_CHARS]
    hint = course.semester
    if course.term_start and course.term_end:
        hint += f" (term runs {course.term_start} to {course.term_end})"
    extraction, _usage = get_llm().structured(
        prompts.SYLLABUS_SYSTEM, prompts.syllabus_prompt(text, hint, timezone), SyllabusExtraction
    )
    tz = _zone(timezone)
    warnings: list[str] = []
    if len(doc.extracted_text or "") > MAX_SYLLABUS_CHARS:
        warnings.append("Syllabus was long; only the first part was analyzed.")

    existing_cats = {_norm(c.name) for c in course.grade_categories}
    cats = []
    for c in extraction.grading_categories:
        try:
            w = Decimal(str(c.weight_percent)).quantize(Decimal("0.01"))
        except InvalidOperation:
            continue
        if not (0 <= w <= 100) or not c.name.strip():
            warnings.append(f"Ignored invalid grading category '{c.name}' ({c.weight_percent}%).")
            continue
        cats.append(ProposedCategory(name=c.name.strip(), weight_percent=w, exists=_norm(c.name) in existing_cats))
    total = sum((c.weight_percent for c in cats), Decimal(0))
    if cats and total != 100:
        warnings.append(f"Grading weights total {total}%, not 100%.")

    existing = {
        (_norm(a.title), _day(a.due_date))
        for a in db.scalars(select(Assignment).where(Assignment.course_id == course.id))
    }
    seen = set()
    assignments = []
    for a in extraction.assignments:
        if not a.title.strip():
            continue
        due, w = parse_due(a.due_date, tz, course.term_start, course.term_end)
        if due is None and a.due_date is None and a.date_note:
            w.append(f"Ambiguous date: “{a.date_note}”")
        key = (_norm(a.title), _day(due))
        if key in seen:
            continue
        seen.add(key)
        assignments.append(
            ProposedAssignment(
                title=a.title.strip()[:200], kind=a.kind, due_date=due, date_note=a.date_note,
                category_name=a.category_name, priority=KIND_PRIORITY.get(a.kind, "medium"),  # type: ignore[arg-type]
                duplicate=key in existing, warnings=w,
            )
        )
    assignments.sort(key=lambda x: (x.due_date is None, x.due_date or datetime.max.replace(tzinfo=tz)))

    return SyllabusProposal(
        document_id=doc.id, course_id=course.id, course_name=extraction.course_name, course_code=extraction.course_code,
        instructor=extraction.instructor, semester=extraction.semester, categories=cats, weights_total=total,
        assignments=assignments, policies=extraction.policies[:12], warnings=warnings,
    )


def confirm(db: Session, course: Course, doc: Document, body: SyllabusConfirmRequest) -> SyllabusConfirmResponse:
    if body.update_course and body.instructor and not course.instructor:
        course.instructor = body.instructor[:120]

    cats_by_name = {_norm(c.name): c for c in course.grade_categories}
    created_cats = 0
    running = sum((c.weight_percent for c in course.grade_categories), Decimal(0))
    for c in body.categories:
        if _norm(c.name) in cats_by_name:
            continue
        if running + c.weight_percent > 100:
            continue
        gc = GradeCategory(course_id=course.id, name=c.name, weight_percent=c.weight_percent)
        db.add(gc)
        db.flush()
        cats_by_name[_norm(c.name)] = gc
        running += c.weight_percent
        created_cats += 1

    existing = {
        (_norm(a.title), _day(a.due_date))
        for a in db.scalars(select(Assignment).where(Assignment.course_id == course.id))
    }
    created = skipped = 0
    for a in body.assignments:
        if a.due_date is not None and a.due_date.tzinfo is None:
            continue
        key = (_norm(a.title), _day(a.due_date))
        if key in existing:
            skipped += 1
            continue
        cat = cats_by_name.get(_norm(a.category_name)) if a.category_name else None
        db.add(
            Assignment(
                course_id=course.id, title=a.title, due_date=a.due_date, priority=a.priority,
                grade_category_id=cat.id if cat else None, source_document_id=doc.id,
            )
        )
        existing.add(key)
        created += 1
    db.commit()
    return SyllabusConfirmResponse(created_assignments=created, skipped_duplicates=skipped, created_categories=created_cats)
