import uuid
from datetime import date, datetime, time
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.common import NonBlank, ORMModel

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class CourseCreate(BaseModel):
    name: NonBlank = Field(max_length=200)
    code: NonBlank = Field(max_length=40)
    semester: NonBlank = Field(max_length=60)
    instructor: str | None = Field(default=None, max_length=120)
    credits: int | None = Field(default=None, ge=0, le=20)
    color: HexColor | None = None
    term_start: date | None = None
    term_end: date | None = None

    @model_validator(mode="after")
    def check_term(self):
        if self.term_start and self.term_end and self.term_end < self.term_start:
            raise ValueError("term_end must be on or after term_start")
        return self


class CourseUpdate(BaseModel):
    name: NonBlank | None = Field(default=None, max_length=200)
    code: NonBlank | None = Field(default=None, max_length=40)
    semester: NonBlank | None = Field(default=None, max_length=60)
    instructor: str | None = Field(default=None, max_length=120)
    credits: int | None = Field(default=None, ge=0, le=20)
    color: HexColor | None = None
    term_start: date | None = None
    term_end: date | None = None


class MeetingCreate(BaseModel):
    day_of_week: int = Field(ge=0, le=6, description="0=Monday .. 6=Sunday")
    start_time: time
    end_time: time
    location: str | None = Field(default=None, max_length=120)
    kind: str = Field(default="Lecture", max_length=30)

    @model_validator(mode="after")
    def check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class MeetingOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    day_of_week: int
    start_time: time
    end_time: time
    location: str | None
    kind: str


class CourseOut(ORMModel):
    id: uuid.UUID
    name: str
    code: str
    semester: str
    instructor: str | None
    credits: int | None
    color: str
    term_start: date | None
    term_end: date | None
    created_at: datetime
    updated_at: datetime
    meetings: list[MeetingOut] = []
    open_assignments: int = 0
