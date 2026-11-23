import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.deps import DB, CurrentUser
from app.errors import not_found
from app.models import Course, CourseMeeting
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate, MeetingCreate, MeetingOut
from app.services import access
from app.services.planning import open_assignment_counts

router = APIRouter(tags=["courses"])

PALETTE = ["#f59e0b", "#ec4899", "#8b5cf6", "#10b981", "#6366f1", "#06b6d4", "#ef4444", "#84cc16"]


def _out(course: Course, open_count: int = 0) -> CourseOut:
    out = CourseOut.model_validate(course)
    out.open_assignments = open_count
    return out


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(body: CourseCreate, db: DB, user: CurrentUser) -> CourseOut:
    data = body.model_dump()
    if not data.get("color"):
        n = db.query(Course).filter(Course.user_id == user.id).count()
        data["color"] = PALETTE[n % len(PALETTE)]
    course = Course(user_id=user.id, **data)
    db.add(course)
    db.commit()
    db.refresh(course)
    return _out(course)


@router.get("/courses", response_model=list[CourseOut])
def list_courses(db: DB, user: CurrentUser) -> list[CourseOut]:
    courses = db.scalars(
        select(Course)
        .where(Course.user_id == user.id)
        .options(selectinload(Course.meetings))
        .order_by(Course.code, Course.created_at)
    ).all()
    counts = open_assignment_counts(db, user)
    return [_out(c, counts.get(c.id, 0)) for c in courses]


@router.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: uuid.UUID, db: DB, user: CurrentUser) -> CourseOut:
    course = access.get_course(db, user, course_id)
    return _out(course, open_assignment_counts(db, user).get(course.id, 0))


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: uuid.UUID, body: CourseUpdate, db: DB, user: CurrentUser) -> CourseOut:
    course = access.get_course(db, user, course_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is None and k in ("name", "code", "semester", "color"):
            continue
        setattr(course, k, v)
    db.commit()
    db.refresh(course)
    return _out(course, open_assignment_counts(db, user).get(course.id, 0))


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    course = access.get_course(db, user, course_id)
    db.delete(course)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/courses/{course_id}/meetings", response_model=MeetingOut, status_code=status.HTTP_201_CREATED)
def add_meeting(course_id: uuid.UUID, body: MeetingCreate, db: DB, user: CurrentUser) -> CourseMeeting:
    course = access.get_course(db, user, course_id)
    m = CourseMeeting(course_id=course.id, **body.model_dump())
    db.add(m)
    db.commit()
    return m


@router.get("/courses/{course_id}/meetings", response_model=list[MeetingOut])
def list_meetings(course_id: uuid.UUID, db: DB, user: CurrentUser) -> list[CourseMeeting]:
    return access.get_course(db, user, course_id).meetings


@router.delete("/meetings/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting(meeting_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    m = db.scalar(
        select(CourseMeeting).join(Course).where(CourseMeeting.id == meeting_id, Course.user_id == user.id)
    )
    if m is None:
        raise not_found("Meeting")
    db.delete(m)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
