import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import NonBlank, ORMModel


# ---------- chat ----------
class ChatRequest(BaseModel):
    message: NonBlank = Field(max_length=4000)
    session_id: uuid.UUID | None = None
    course_id: uuid.UUID | None = None


class ChatSessionCreate(BaseModel):
    course_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)


class ChatSessionOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID | None
    title: str
    created_at: datetime


class ChatMessageOut(ORMModel):
    id: uuid.UUID
    chat_session_id: uuid.UUID
    role: str
    content: str
    citation_json: list[dict[str, Any]]
    created_at: datetime


class ChatResponse(BaseModel):
    session: ChatSessionOut
    user_message: ChatMessageOut
    message: ChatMessageOut


class SearchHit(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    course_id: str
    course_code: str
    chunk_index: int
    content: str
    score: float
    page_start: int | None
    page_end: int | None


# ---------- syllabus (LLM output schema: keep it simple and fully required for structured outputs) ----------
class ExtractedAssignment(BaseModel):
    title: str
    kind: Literal["homework", "exam", "quiz", "project", "lab", "paper", "presentation", "other"]
    due_date: str | None = Field(description="ISO date or datetime, or null if not stated exactly")
    date_note: str | None = Field(description="Original wording when the date is ambiguous, else null")
    category_name: str | None = Field(description="Which grading category this belongs to, if clear")


class ExtractedCategory(BaseModel):
    name: str
    weight_percent: float


class SyllabusExtraction(BaseModel):
    course_name: str | None
    course_code: str | None
    instructor: str | None
    semester: str | None
    grading_categories: list[ExtractedCategory]
    assignments: list[ExtractedAssignment]
    policies: list[str] = Field(description="Short summaries of key policies: late work, attendance, etc.")


class ProposedAssignment(BaseModel):
    title: str
    kind: str
    due_date: datetime | None
    date_note: str | None
    category_name: str | None
    priority: Literal["low", "medium", "high"]
    duplicate: bool = False
    warnings: list[str] = []


class ProposedCategory(BaseModel):
    name: str
    weight_percent: Decimal
    exists: bool = False


class SyllabusProposal(BaseModel):
    document_id: uuid.UUID
    course_id: uuid.UUID
    course_name: str | None
    course_code: str | None
    instructor: str | None
    semester: str | None
    categories: list[ProposedCategory]
    weights_total: Decimal
    assignments: list[ProposedAssignment]
    policies: list[str]
    warnings: list[str]


class SyllabusParseRequest(BaseModel):
    document_id: uuid.UUID
    timezone: str = Field(default="UTC", max_length=64)


class ConfirmAssignment(BaseModel):
    title: NonBlank = Field(max_length=200)
    due_date: datetime | None = None
    priority: Literal["low", "medium", "high"] = "medium"
    category_name: str | None = None


class ConfirmCategory(BaseModel):
    name: NonBlank = Field(max_length=100)
    weight_percent: Decimal = Field(ge=0, le=100)


class SyllabusConfirmRequest(BaseModel):
    document_id: uuid.UUID
    update_course: bool = True
    instructor: str | None = None
    categories: list[ConfirmCategory] = []
    assignments: list[ConfirmAssignment] = []


class SyllabusConfirmResponse(BaseModel):
    created_assignments: int
    skipped_duplicates: int
    created_categories: int


# ---------- study ----------
class GeneratedQuestion(BaseModel):
    question_text: str
    question_type: Literal["multiple_choice", "true_false", "short_answer"]
    options: list[str]
    correct_answer: str
    explanation: str


class GeneratedQuiz(BaseModel):
    title: str
    questions: list[GeneratedQuestion]


class GeneratedCard(BaseModel):
    front: str
    back: str


class GeneratedDeck(BaseModel):
    title: str
    cards: list[GeneratedCard]


class GenerateRequest(BaseModel):
    course_id: uuid.UUID
    document_id: uuid.UUID | None = None
    topic: str | None = Field(default=None, max_length=300)
    count: int = Field(default=10, ge=1, le=30)
    question_types: list[Literal["multiple_choice", "true_false", "short_answer"]] = [
        "multiple_choice", "true_false", "short_answer",
    ]


class QuizQuestionOut(ORMModel):
    id: uuid.UUID
    position: int
    question_text: str
    question_type: str
    options_json: list[str]
    correct_answer: str
    explanation: str | None


class QuizOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    source_document_id: uuid.UUID | None
    title: str
    created_at: datetime
    questions: list[QuizQuestionOut] = []


class QuizSummary(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    created_at: datetime
    question_count: int = 0


class DeckCreate(BaseModel):
    course_id: uuid.UUID
    title: NonBlank = Field(max_length=200)


class CardCreate(BaseModel):
    front_text: NonBlank = Field(max_length=2000)
    back_text: NonBlank = Field(max_length=4000)


class CardUpdate(BaseModel):
    front_text: NonBlank | None = Field(default=None, max_length=2000)
    back_text: NonBlank | None = Field(default=None, max_length=4000)


class CardOut(ORMModel):
    id: uuid.UUID
    deck_id: uuid.UUID
    front_text: str
    back_text: str
    difficulty: int
    ease: float
    interval_days: float
    repetitions: int
    next_review_at: datetime


class DeckOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    created_at: datetime
    card_count: int = 0
    due_count: int = 0


class ReviewRequest(BaseModel):
    rating: Literal["again", "hard", "good", "easy"]


class ReviewQueue(BaseModel):
    deck: DeckOut
    due: list[CardOut]
    total: int
    previews: dict[str, dict[str, str]]  # card_id -> rating -> label


class CardHelpRequest(BaseModel):
    action: Literal["explain", "example", "memo", "ask"]
    question: str | None = Field(default=None, max_length=1000)


class CardHelpResponse(BaseModel):
    text: str


class DocumentOut(ORMModel):
    id: uuid.UUID
    course_id: uuid.UUID
    type: str
    title: str
    original_filename: str
    content_type: str
    size_bytes: int
    page_count: int | None
    processing_status: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    chunk_count: int = 0


class DocumentStatus(BaseModel):
    id: uuid.UUID
    processing_status: str
    error_message: str | None


class DocumentDetail(DocumentOut):
    preview_text: str | None = None


class TermDates(BaseModel):
    start: date | None
    end: date | None
