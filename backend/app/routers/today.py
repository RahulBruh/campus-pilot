from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.deps import DB, CurrentUser
from app.schemas.assignment import AssignmentWithCourse
from app.services.planning import assignment_with_course, list_user_assignments, meetings_on, overdue_assignments

router = APIRouter(tags=["today"])


class ScheduleItem(BaseModel):
    meeting_id: str
    course_id: str
    course_code: str
    course_name: str
    course_color: str
    kind: str
    location: str | None
    start: datetime
    end: datetime
    status: str  # past | now | upcoming


class TermProgress(BaseModel):
    semester: str
    week: int
    total_weeks: int


class TodayResponse(BaseModel):
    date: date
    timezone: str
    schedule: list[ScheduleItem]
    next_class: ScheduleItem | None
    due_today: list[AssignmentWithCourse]
    overdue: list[AssignmentWithCourse]
    upcoming: list[AssignmentWithCourse]
    term: TermProgress | None


class WeekEvent(BaseModel):
    kind: str  # class | due
    title: str
    course_id: str
    course_code: str
    course_color: str
    start: datetime
    end: datetime
    location: str | None = None
    assignment_id: str | None = None
    completed: bool = False


def _tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


@router.get("/today", response_model=TodayResponse)
def today(db: DB, user: CurrentUser, tz: str = Query("UTC", max_length=64)) -> TodayResponse:
    zone = _tz(tz)
    now = datetime.now(zone)
    day = now.date()
    start_of_day = datetime.combine(day, time.min, zone)
    end_of_day = start_of_day + timedelta(days=1)

    schedule: list[ScheduleItem] = []
    for m in meetings_on(db, user, day):
        s = datetime.combine(day, m.start_time, zone)
        e = datetime.combine(day, m.end_time, zone)
        status = "past" if e <= now else ("now" if s <= now else "upcoming")
        schedule.append(
            ScheduleItem(
                meeting_id=str(m.id), course_id=str(m.course_id), course_code=m.course.code,
                course_name=m.course.name, course_color=m.course.color, kind=m.kind, location=m.location,
                start=s, end=e, status=status,
            )
        )
    next_class = next((s for s in schedule if s.status in ("now", "upcoming")), None)

    due_today = list_user_assignments(db, user, start=start_of_day, end=end_of_day)
    overdue = overdue_assignments(db, user, start_of_day.astimezone(UTC))
    upcoming = list_user_assignments(db, user, start=end_of_day, end=end_of_day + timedelta(days=7))

    term = None
    from app.models import Course
    from sqlalchemy import select

    courses = db.scalars(
        select(Course).where(Course.user_id == user.id, Course.term_start.is_not(None), Course.term_end.is_not(None))
    ).all()
    current = [c for c in courses if c.term_start <= day <= c.term_end]
    if current:
        c = current[0]
        total = max(1, ((c.term_end - c.term_start).days // 7) + 1)
        week = min(total, ((day - c.term_start).days // 7) + 1)
        term = TermProgress(semester=c.semester, week=week, total_weeks=total)

    return TodayResponse(
        date=day, timezone=str(zone), schedule=schedule, next_class=next_class,
        due_today=[assignment_with_course(a) for a in due_today],
        overdue=[assignment_with_course(a) for a in overdue],
        upcoming=[assignment_with_course(a) for a in upcoming],
        term=term,
    )


@router.get("/schedule/week", response_model=list[WeekEvent])
def week(
    db: DB, user: CurrentUser, start: date, tz: str = Query("UTC", max_length=64)
) -> list[WeekEvent]:
    """Class meetings and assignment due times for the 7 days starting at `start`."""
    zone = _tz(tz)
    events: list[WeekEvent] = []
    for i in range(7):
        day = start + timedelta(days=i)
        for m in meetings_on(db, user, day):
            events.append(
                WeekEvent(
                    kind="class", title=f"{m.course.code} {m.kind}", course_id=str(m.course_id),
                    course_code=m.course.code, course_color=m.course.color,
                    start=datetime.combine(day, m.start_time, zone), end=datetime.combine(day, m.end_time, zone),
                    location=m.location,
                )
            )
    s = datetime.combine(start, time.min, zone)
    for a in list_user_assignments(db, user, start=s, end=s + timedelta(days=7), include_completed=True, limit=500):
        due = a.due_date.astimezone(zone)
        events.append(
            WeekEvent(
                kind="due", title=a.title, course_id=str(a.course_id), course_code=a.course.code,
                course_color=a.course.color, start=due - timedelta(minutes=30), end=due,
                assignment_id=str(a.id), completed=a.completed,
            )
        )
    return sorted(events, key=lambda e: e.start)
