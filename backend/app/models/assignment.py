import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import Timestamps, UUIDPk

PRIORITIES = ("low", "medium", "high")


class GradeCategory(UUIDPk, Base):
    __tablename__ = "grade_categories"
    __table_args__ = (CheckConstraint("weight_percent >= 0 AND weight_percent <= 100", name="ck_weight_range"),)

    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    weight_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))

    course: Mapped["Course"] = relationship(back_populates="grade_categories")  # noqa: F821


class Assignment(UUIDPk, Timestamps, Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint("priority IN ('low','medium','high')", name="ck_assignment_priority"),
        CheckConstraint("length(trim(title)) > 0", name="ck_assignment_title"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    grade_category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("grade_categories.id", ondelete="SET NULL"), index=True
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    priority: Mapped[str] = mapped_column(String(10), default="medium", server_default="medium")

    course: Mapped["Course"] = relationship(back_populates="assignments")  # noqa: F821
    grade_category: Mapped[GradeCategory | None] = relationship()
    grade: Mapped["Grade | None"] = relationship(
        back_populates="assignment", cascade="all, delete-orphan", uselist=False
    )


class Grade(UUIDPk, Timestamps, Base):
    """At most one grade per assignment (MVP). The category comes from the assignment."""

    __tablename__ = "grades"
    __table_args__ = (
        CheckConstraint("score_possible > 0", name="ck_grade_possible"),
        CheckConstraint("score_earned >= 0", name="ck_grade_earned"),
    )

    assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), unique=True, index=True
    )
    score_earned: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    score_possible: Mapped[Decimal] = mapped_column(Numeric(8, 2))

    assignment: Mapped[Assignment] = relationship(back_populates="grade")
