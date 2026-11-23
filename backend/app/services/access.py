"""Ownership-scoped lookups. Every resource is reached through a course owned by the user."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import not_found
from app.models import (
    Assignment,
    ChatSession,
    Course,
    Document,
    Flashcard,
    FlashcardDeck,
    Grade,
    GradeCategory,
    Quiz,
    User,
)


def get_course(db: Session, user: User, course_id: uuid.UUID) -> Course:
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user.id))
    if course is None:
        raise not_found("Course")
    return course


def get_assignment(db: Session, user: User, assignment_id: uuid.UUID) -> Assignment:
    a = db.scalar(
        select(Assignment).join(Course).where(Assignment.id == assignment_id, Course.user_id == user.id)
    )
    if a is None:
        raise not_found("Assignment")
    return a


def get_grade(db: Session, user: User, grade_id: uuid.UUID) -> Grade:
    g = db.scalar(
        select(Grade).join(Assignment).join(Course).where(Grade.id == grade_id, Course.user_id == user.id)
    )
    if g is None:
        raise not_found("Grade")
    return g


def get_category(db: Session, user: User, category_id: uuid.UUID) -> GradeCategory:
    c = db.scalar(
        select(GradeCategory).join(Course).where(GradeCategory.id == category_id, Course.user_id == user.id)
    )
    if c is None:
        raise not_found("Grade category")
    return c


def get_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    d = db.scalar(select(Document).join(Course).where(Document.id == document_id, Course.user_id == user.id))
    if d is None:
        raise not_found("Document")
    return d


def get_chat_session(db: Session, user: User, session_id: uuid.UUID) -> ChatSession:
    s = db.scalar(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user.id))
    if s is None:
        raise not_found("Chat session")
    return s


def get_quiz(db: Session, user: User, quiz_id: uuid.UUID) -> Quiz:
    q = db.scalar(select(Quiz).join(Course).where(Quiz.id == quiz_id, Course.user_id == user.id))
    if q is None:
        raise not_found("Quiz")
    return q


def get_deck(db: Session, user: User, deck_id: uuid.UUID) -> FlashcardDeck:
    d = db.scalar(
        select(FlashcardDeck).join(Course).where(FlashcardDeck.id == deck_id, Course.user_id == user.id)
    )
    if d is None:
        raise not_found("Deck")
    return d


def get_card(db: Session, user: User, card_id: uuid.UUID) -> Flashcard:
    c = db.scalar(
        select(Flashcard)
        .join(FlashcardDeck)
        .join(Course)
        .where(Flashcard.id == card_id, Course.user_id == user.id)
    )
    if c is None:
        raise not_found("Flashcard")
    return c
