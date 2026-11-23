import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import NonBlank, ORMModel

Priority = Literal["low", "medium", "high"]


def _require_tz(v: datetime | None) -> datetime | None:
    if v is not None and v.tzinfo is None:
        raise ValueError("due_date must include a timezone offset, e.g. 2026-12-01T23:59:00-06:00")
    return v


class AssignmentCreate(BaseModel):
    title: NonBlank = Field(max_length=200)
    description: str | None = None
    due_date: datetime | None = None
    priority: Priority = "medium"
    grade_category_id: uuid.UUID | None = None

    _tz = field_validator("due_date")(_require_tz)


class AssignmentUpdate(BaseModel):
    title: NonBlank | None = Field(default=None, max_length=200)
    description: str | None = None
    due_date: datetime | None = None
    priority: Priority | None = None
    completed: bool | None = None
    grade_category_id: uuid.UUID | None = None

    _tz = field_validator("due_date")(_require_tz)


class GradeIn(BaseModel):
    score_earned: Decimal = Field(ge=0, max_digits=8, decimal_places=2)
    score_possible: Decimal = Field(gt=0, max_digits=8, decimal_places=2)


class GradeOut(ORMModel):
    id: uuid.UUID
    assignment_id: uuid.UUID
    score_earned: Decimal
    score_possible: Decimal


class AssignmentOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    description: str | None
    due_date: datetime | None
    completed: bool
    priority: str
    grade_category_id: uuid.UUID | None
    source_document_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    grade: GradeOut | None = None


class AssignmentWithCourse(AssignmentOut):
    course_code: str
    course_name: str
    course_color: str


class GradeCategoryIn(BaseModel):
    name: NonBlank = Field(max_length=100)
    weight_percent: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)


class GradeCategoryOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    name: str
    weight_percent: Decimal


class CategorySummary(BaseModel):
    id: uuid.UUID
    name: str
    weight_percent: Decimal
    graded_count: int
    earned: Decimal
    possible: Decimal
    average_percent: Decimal | None


class GradeSummary(BaseModel):
    course_id: uuid.UUID
    weights_total: Decimal
    scheme_complete: bool
    current_percent: Decimal | None
    letter: str | None
    graded_weight: Decimal
    categories: list[CategorySummary]


class RequiredScoreRequest(BaseModel):
    target_percent: Decimal = Field(ge=0, le=100)
    item_weight_percent: Decimal = Field(
        gt=0, le=100, description="Weight of the upcoming item as a percent of the final course grade (e.g. final exam = 40)."
    )


class RequiredScoreResponse(BaseModel):
    target_percent: Decimal
    required_percent: Decimal | None
    achievable: bool
    explanation: str
