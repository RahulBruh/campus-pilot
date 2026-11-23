"""AI quiz + flashcard generation with validation before persistence."""

from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.llm_client import LLMError, get_llm
from app.models import Course, Flashcard, FlashcardDeck, Quiz, QuizQuestion, User
from app.schemas.ai import GeneratedDeck, GeneratedQuestion, GeneratedQuiz, GenerateRequest
from app.services import retrieval


class NoMaterialError(ValueError):
    pass


def validate_question(q: GeneratedQuestion) -> GeneratedQuestion | None:
    text = q.question_text.strip()
    answer = q.correct_answer.strip()
    if not text or not answer:
        return None
    if q.question_type == "multiple_choice":
        opts = [o.strip() for o in q.options if o.strip()]
        if len(opts) < 3 or len(set(opts)) != len(opts):
            return None
        match = next((o for o in opts if o.lower() == answer.lower()), None)
        if match is None:
            return None
        return q.model_copy(update={"options": opts, "correct_answer": match, "question_text": text})
    if q.question_type == "true_false":
        norm = answer.capitalize()
        if norm not in ("True", "False"):
            return None
        return q.model_copy(update={"options": ["True", "False"], "correct_answer": norm, "question_text": text})
    return q.model_copy(update={"options": [], "question_text": text, "correct_answer": answer})


def _material(db: Session, user: User, req: GenerateRequest) -> str:
    material, _ = retrieval.material_for(
        db, user, course_id=req.course_id, document_id=req.document_id, topic=req.topic
    )
    if len(material) < 200:
        raise NoMaterialError(
            "Not enough processed course material to generate from. Upload notes or wait for processing to finish."
        )
    return material


def generate_quiz(db: Session, user: User, course: Course, req: GenerateRequest) -> Quiz:
    material = _material(db, user, req)
    types = ", ".join(req.question_types)
    focus = f" Focus on: {req.topic}." if req.topic else ""
    instructions = (
        f"Write {req.count} questions using these types: {types}.{focus} "
        f"Give the quiz a short descriptive title."
    )
    result, _ = get_llm().structured(prompts.QUIZ_SYSTEM, prompts.material_prompt(material, instructions), GeneratedQuiz)
    valid = [v for q in result.questions if q.question_type in req.question_types and (v := validate_question(q))]
    if not valid:
        raise LLMError("The generated quiz had no valid questions. Please try again.")
    quiz = Quiz(
        course_id=course.id, created_by=user.id, source_document_id=req.document_id,
        title=(result.title.strip() or f"{course.code} practice quiz")[:200],
    )
    db.add(quiz)
    db.flush()
    for i, q in enumerate(valid[: req.count]):
        db.add(
            QuizQuestion(
                quiz_id=quiz.id, position=i, question_text=q.question_text, question_type=q.question_type,
                options_json=q.options, correct_answer=q.correct_answer, explanation=q.explanation.strip() or None,
            )
        )
    db.commit()
    db.refresh(quiz)
    return quiz


def generate_deck(db: Session, user: User, course: Course, req: GenerateRequest) -> FlashcardDeck:
    material = _material(db, user, req)
    focus = f" Focus on: {req.topic}." if req.topic else ""
    instructions = f"Write {req.count} flashcards.{focus} Give the deck a short descriptive title."
    result, _ = get_llm().structured(
        prompts.FLASHCARD_SYSTEM, prompts.material_prompt(material, instructions), GeneratedDeck
    )
    seen = set()
    cards = []
    for c in result.cards:
        front, back = c.front.strip(), c.back.strip()
        if not front or not back or front.lower() in seen:
            continue
        seen.add(front.lower())
        cards.append((front[:2000], back[:4000]))
    if not cards:
        raise LLMError("The generated deck had no valid cards. Please try again.")
    deck = FlashcardDeck(course_id=course.id, title=(result.title.strip() or f"{course.code} flashcards")[:200])
    db.add(deck)
    db.flush()
    for front, back in cards[: req.count]:
        db.add(Flashcard(deck_id=deck.id, front_text=front, back_text=back))
    db.commit()
    db.refresh(deck)
    return deck


HELP_PROMPTS = {
    "explain": "Explain the concept on this card in plain language so it sticks.",
    "example": "Give one concrete, realistic example that illustrates this card.",
    "memo": "Give a short memorable mnemonic or memory hook for this card.",
}


def card_help(front: str, back: str, action: str, question: str | None) -> str:
    ask = HELP_PROMPTS.get(action) or (question or "Explain this card.")
    content = f"<card>\nFront: {front}\nBack: {back}\n</card>\n\n{ask}"
    return get_llm().complete(prompts.FLASHCARD_HELP_SYSTEM, [{"role": "user", "content": content}], max_tokens=800).text
