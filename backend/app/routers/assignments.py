import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import selectinload

from app.deps import DB, CurrentUser
from app.errors import bad_request
from app.models import Assignment
from app.schemas.assignment import (
    AssignmentCreate,
    AssignmentOut,
    AssignmentUpdate,
    AssignmentWithCourse,
)
from app.schemas.common import Page
from app.services import access
from app.services.planning import assignment_with_course, list_user_assignments, overdue_assignments

router = APIRouter(tags=["assignments"])


def _check_category(db, user, course_id: uuid.UUID, category_id: uuid.UUID | None) -> None:
    if category_id is None:
        return
    cat = access.get_category(db, user, category_id)
    if cat.course_id != course_id:
        raise bad_request("Grade category belongs to a different course")


@router.post(
    "/courses/{course_id}/assignments", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED
)
def create_assignment(course_id: uuid.UUID, body: AssignmentCreate, db: DB, user: CurrentUser) -> Assignment:
    course = access.get_course(db, user, course_id)
    _check_category(db, user, course.id, body.grade_category_id)
    a = Assignment(course_id=course.id, **body.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.get("/courses/{course_id}/assignments", response_model=Page[AssignmentOut])
def list_course_assignments(
    course_id: uuid.UUID,
    db: DB,
    user: CurrentUser,
    completed: bool | None = None,
    priority: Literal["low", "medium", "high"] | None = None,
    sort: Literal["due_date", "-due_date", "created_at", "priority"] = "due_date",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AssignmentOut]:
    course = access.get_course(db, user, course_id)
    stmt = select(Assignment).where(Assignment.course_id == course.id)
    if completed is not None:
        stmt = stmt.where(Assignment.completed.is_(completed))
    if priority:
        stmt = stmt.where(Assignment.priority == priority)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "due_date": [Assignment.due_date.asc().nulls_last()],
        "-due_date": [Assignment.due_date.desc().nulls_last()],
        "created_at": [Assignment.created_at.desc()],
        "priority": [case({"high": 0, "medium": 1, "low": 2}, value=Assignment.priority), Assignment.due_date],
    }[sort]
    rows = db.scalars(
        stmt.options(selectinload(Assignment.grade)).order_by(*order, Assignment.id).limit(limit).offset(offset)
    ).all()
    return Page(items=[AssignmentOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.get("/assignments/upcoming", response_model=list[AssignmentWithCourse])
def upcoming(
    db: DB,
    user: CurrentUser,
    days: Annotated[int, Query(ge=1, le=365)] = 14,
    include_overdue: bool = True,
    include_no_date: bool = False,
) -> list[AssignmentWithCourse]:
    now = datetime.now(UTC)
    items = []
    if include_overdue:
        items += overdue_assignments(db, user, now)
    items += list_user_assignments(db, user, start=now, end=now + timedelta(days=days))
    if include_no_date:
        items += [a for a in list_user_assignments(db, user) if a.due_date is None]
    return [assignment_with_course(a) for a in items]


@router.get("/assignments", response_model=list[AssignmentWithCourse])
def all_assignments(
    db: DB,
    user: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
    include_completed: bool = True,
) -> list[AssignmentWithCourse]:
    items = list_user_assignments(db, user, start=start, end=end, include_completed=include_completed, limit=500)
    return [assignment_with_course(a) for a in items]


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: uuid.UUID, db: DB, user: CurrentUser) -> Assignment:
    return access.get_assignment(db, user, assignment_id)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(assignment_id: uuid.UUID, body: AssignmentUpdate, db: DB, user: CurrentUser) -> Assignment:
    a = access.get_assignment(db, user, assignment_id)
    data = body.model_dump(exclude_unset=True)
    if "grade_category_id" in data:
        _check_category(db, user, a.course_id, data["grade_category_id"])
    for k, v in data.items():
        if v is None and k in ("title", "priority", "completed"):
            continue
        setattr(a, k, v)
    db.commit()
    db.refresh(a)
    return a


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(assignment_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    a = access.get_assignment(db, user, assignment_id)
    db.delete(a)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
