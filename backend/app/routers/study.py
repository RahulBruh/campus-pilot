import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Response, status
from sqlalchemy import case, func, select

from app.ai.llm_client import LLMError
from app.deps import DB, AIQuota, CurrentUser
from app.errors import service_unavailable
from app.models import Course, Flashcard, FlashcardDeck, Quiz, QuizQuestion
from app.schemas.ai import (
    CardCreate,
    CardHelpRequest,
    CardHelpResponse,
    CardOut,
    CardUpdate,
    DeckCreate,
    DeckOut,
    QuizOut,
    QuizSummary,
    ReviewQueue,
    ReviewRequest,
)
from app.services import access, srs, study

router = APIRouter(tags=["study"])


# ---------------- quizzes ----------------
@router.get("/quizzes", response_model=list[QuizSummary])
def list_quizzes(db: DB, user: CurrentUser, course_id: uuid.UUID | None = None) -> list[QuizSummary]:
    stmt = (
        select(Quiz, func.count(QuizQuestion.id))
        .join(Course)
        .outerjoin(QuizQuestion)
        .where(Course.user_id == user.id)
        .group_by(Quiz.id)
        .order_by(Quiz.created_at.desc())
    )
    if course_id:
        stmt = stmt.where(Quiz.course_id == course_id)
    out = []
    for quiz, n in db.execute(stmt):
        s = QuizSummary.model_validate(quiz)
        s.question_count = n
        out.append(s)
    return out


@router.get("/quizzes/{quiz_id}", response_model=QuizOut)
def get_quiz(quiz_id: uuid.UUID, db: DB, user: CurrentUser) -> Quiz:
    return access.get_quiz(db, user, quiz_id)


@router.delete("/quizzes/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quiz(quiz_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    db.delete(access.get_quiz(db, user, quiz_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------- decks ----------------
def _deck_stats(db, deck_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
    if not deck_ids:
        return {}
    now = datetime.now(UTC)
    rows = db.execute(
        select(
            Flashcard.deck_id,
            func.count(),
            func.sum(case((Flashcard.next_review_at <= now, 1), else_=0)),
        )
        .where(Flashcard.deck_id.in_(deck_ids))
        .group_by(Flashcard.deck_id)
    ).all()
    return {d: (n, int(due or 0)) for d, n, due in rows}


def _deck_out(deck: FlashcardDeck, stats: dict) -> DeckOut:
    out = DeckOut.model_validate(deck)
    out.card_count, out.due_count = stats.get(deck.id, (0, 0))
    return out


@router.get("/decks", response_model=list[DeckOut])
def list_decks(db: DB, user: CurrentUser, course_id: uuid.UUID | None = None) -> list[DeckOut]:
    stmt = select(FlashcardDeck).join(Course).where(Course.user_id == user.id).order_by(FlashcardDeck.created_at.desc())
    if course_id:
        stmt = stmt.where(FlashcardDeck.course_id == course_id)
    decks = db.scalars(stmt).all()
    stats = _deck_stats(db, [d.id for d in decks])
    return [_deck_out(d, stats) for d in decks]


@router.post("/decks", response_model=DeckOut, status_code=status.HTTP_201_CREATED)
def create_deck(body: DeckCreate, db: DB, user: CurrentUser) -> DeckOut:
    course = access.get_course(db, user, body.course_id)
    deck = FlashcardDeck(course_id=course.id, title=body.title)
    db.add(deck)
    db.commit()
    return _deck_out(deck, {})


@router.get("/decks/{deck_id}/cards", response_model=list[CardOut])
def list_cards(deck_id: uuid.UUID, db: DB, user: CurrentUser) -> list[Flashcard]:
    return access.get_deck(db, user, deck_id).cards


@router.delete("/decks/{deck_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deck(deck_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    db.delete(access.get_deck(db, user, deck_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/decks/{deck_id}/review", response_model=ReviewQueue)
def review_queue(deck_id: uuid.UUID, db: DB, user: CurrentUser, all_cards: bool = False) -> ReviewQueue:
    deck = access.get_deck(db, user, deck_id)
    now = datetime.now(UTC)
    stmt = select(Flashcard).where(Flashcard.deck_id == deck.id).order_by(Flashcard.next_review_at)
    if not all_cards:
        stmt = stmt.where(Flashcard.next_review_at <= now)
    due = db.scalars(stmt).all()
    stats = _deck_stats(db, [deck.id])
    previews = {
        str(c.id): srs.preview(srs.CardState(c.ease, c.interval_days, c.repetitions), now) for c in due
    }
    return ReviewQueue(
        deck=_deck_out(deck, stats), due=[CardOut.model_validate(c) for c in due],
        total=stats.get(deck.id, (0, 0))[0], previews=previews,
    )


@router.post("/decks/{deck_id}/cards", response_model=CardOut, status_code=status.HTTP_201_CREATED)
def create_card(deck_id: uuid.UUID, body: CardCreate, db: DB, user: CurrentUser) -> Flashcard:
    deck = access.get_deck(db, user, deck_id)
    card = Flashcard(deck_id=deck.id, **body.model_dump())
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


@router.patch("/flashcards/{card_id}", response_model=CardOut)
def update_card(card_id: uuid.UUID, body: CardUpdate, db: DB, user: CurrentUser) -> Flashcard:
    card = access.get_card(db, user, card_id)
    for k, v in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(card, k, v)
    db.commit()
    return card


@router.delete("/flashcards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_card(card_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    db.delete(access.get_card(db, user, card_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/flashcards/{card_id}/review", response_model=CardOut)
def review_card(card_id: uuid.UUID, body: ReviewRequest, db: DB, user: CurrentUser) -> Flashcard:
    card = access.get_card(db, user, card_id)
    state, due = srs.schedule(srs.CardState(card.ease, card.interval_days, card.repetitions), body.rating, datetime.now(UTC))
    card.ease, card.interval_days, card.repetitions = state.ease, state.interval_days, state.repetitions
    card.next_review_at = due
    card.difficulty = srs.RATING_VALUE[body.rating]
    db.commit()
    return card


@router.post("/flashcards/{card_id}/help", response_model=CardHelpResponse, dependencies=[AIQuota])
def card_help(card_id: uuid.UUID, body: CardHelpRequest, db: DB, user: CurrentUser) -> CardHelpResponse:
    card = access.get_card(db, user, card_id)
    try:
        return CardHelpResponse(text=study.card_help(card.front_text, card.back_text, body.action, body.question))
    except LLMError as e:
        raise service_unavailable(str(e)) from e
