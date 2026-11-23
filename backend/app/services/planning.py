"""Structured academic queries shared by REST, chat context, and MCP."""

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Assignment, Course, CourseMeeting, GradeCategory, User
from app.schemas.assignment import AssignmentWithCourse, CategorySummary, GradeSummary
from app.services import grades as grade_calc


def assignment_with_course(a: Assignment) -> AssignmentWithCourse:
    base = AssignmentWithCourse.model_validate(
        {
            **{k: getattr(a, k) for k in (
                "id", "course_id", "title", "description", "due_date", "completed", "priority",
                "grade_category_id", "source_document_id", "created_at", "updated_at",
            )},
            "grade": a.grade,
            "course_code": a.course.code,
            "course_name": a.course.name,
            "course_color": a.course.color,
        }
    )
    return base


def list_user_assignments(
    db: Session,
    user: User,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    include_completed: bool = False,
    course_id: uuid.UUID | None = None,
    limit: int = 100,
) -> list[Assignment]:
    stmt = (
        select(Assignment)
        .join(Course)
        .where(Course.user_id == user.id)
        .options(selectinload(Assignment.course), selectinload(Assignment.grade))
    )
    if course_id:
        stmt = stmt.where(Assignment.course_id == course_id)
    if not include_completed:
        stmt = stmt.where(Assignment.completed.is_(False))
    if start:
        stmt = stmt.where(Assignment.due_date >= start)
    if end:
        stmt = stmt.where(Assignment.due_date < end)
    stmt = stmt.order_by(Assignment.due_date.asc().nulls_last(), Assignment.created_at).limit(limit)
    return list(db.scalars(stmt))


def overdue_assignments(db: Session, user: User, now: datetime) -> list[Assignment]:
    stmt = (
        select(Assignment)
        .join(Course)
        .where(Course.user_id == user.id, Assignment.completed.is_(False), Assignment.due_date < now)
        .options(selectinload(Assignment.course), selectinload(Assignment.grade))
        .order_by(Assignment.due_date)
    )
    return list(db.scalars(stmt))


def open_assignment_counts(db: Session, user: User) -> dict[uuid.UUID, int]:
    rows = db.execute(
        select(Assignment.course_id, func.count())
        .join(Course)
        .where(Course.user_id == user.id, Assignment.completed.is_(False))
        .group_by(Assignment.course_id)
    ).all()
    return {cid: n for cid, n in rows}


def meetings_on(db: Session, user: User, day: date) -> list[CourseMeeting]:
    stmt = (
        select(CourseMeeting)
        .join(Course)
        .where(Course.user_id == user.id, CourseMeeting.day_of_week == day.weekday())
        .options(selectinload(CourseMeeting.course))
        .order_by(CourseMeeting.start_time)
    )
    meetings = list(db.scalars(stmt))
    # respect term dates when set
    return [
        m for m in meetings
        if (m.course.term_start is None or m.course.term_start <= day)
        and (m.course.term_end is None or day <= m.course.term_end)
    ]


def grade_summary(db: Session, course: Course) -> GradeSummary:
    cats = list(
        db.scalars(select(GradeCategory).where(GradeCategory.course_id == course.id).order_by(GradeCategory.name))
    )
    assignments = list(
        db.scalars(
            select(Assignment).where(Assignment.course_id == course.id).options(selectinload(Assignment.grade))
        )
    )
    by_cat: dict[uuid.UUID, list[tuple[Decimal, Decimal]]] = {c.id: [] for c in cats}
    for a in assignments:
        if a.grade and a.grade_category_id in by_cat:
            by_cat[a.grade_category_id].append((a.grade.score_earned, a.grade.score_possible))
    inputs = [grade_calc.CategoryInput(c.id, c.name, c.weight_percent, by_cat[c.id]) for c in cats]
    results, current, graded_weight, total_weight = grade_calc.summarize(inputs)
    return GradeSummary(
        course_id=course.id,
        weights_total=total_weight,
        scheme_complete=total_weight == 100,
        current_percent=current,
        letter=grade_calc.letter_for(current),
        graded_weight=graded_weight,
        categories=[CategorySummary(**r.__dict__) for r in results],
    )


def week_bounds(day: date) -> tuple[date, date]:
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=7)
