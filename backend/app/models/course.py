import uuid
from datetime import date, time

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, SmallInteger, String, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import Timestamps, UUIDPk


class Course(UUIDPk, Timestamps, Base):
    __tablename__ = "courses"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(40))
    semester: Mapped[str] = mapped_column(String(60))
    instructor: Mapped[str | None] = mapped_column(String(120))
    credits: Mapped[int | None] = mapped_column(SmallInteger)
    color: Mapped[str] = mapped_column(String(20), default="#7c6cf2", server_default="#7c6cf2")
    term_start: Mapped[date | None] = mapped_column(Date)
    term_end: Mapped[date | None] = mapped_column(Date)

    user: Mapped["User"] = relationship(back_populates="courses")  # noqa: F821
    meetings: Mapped[list["CourseMeeting"]] = relationship(
        back_populates="course", cascade="all, delete-orphan", order_by="CourseMeeting.day_of_week"
    )
    assignments: Mapped[list["Assignment"]] = relationship(  # noqa: F821
        back_populates="course", cascade="all, delete-orphan"
    )
    grade_categories: Mapped[list["GradeCategory"]] = relationship(  # noqa: F821
        back_populates="course", cascade="all, delete-orphan"
    )


class CourseMeeting(UUIDPk, Base):
    """A recurring weekly class meeting. day_of_week: 0=Mon .. 6=Sun."""

    __tablename__ = "course_meetings"
    __table_args__ = (
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_meeting_dow"),
        CheckConstraint("end_time > start_time", name="ck_meeting_times"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    day_of_week: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    location: Mapped[str | None] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30), default="Lecture", server_default="Lecture")

    course: Mapped[Course] = relationship(back_populates="meetings")
