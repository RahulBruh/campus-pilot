import uuid

from fastapi import APIRouter, Response, status

from app.deps import DB, CurrentUser
from app.errors import bad_request
from app.models import Grade, GradeCategory
from app.schemas.assignment import (
    GradeCategoryIn,
    GradeCategoryOut,
    GradeIn,
    GradeOut,
    GradeSummary,
    RequiredScoreRequest,
    RequiredScoreResponse,
)
from app.services import access
from app.services import grades as grade_calc
from app.services.planning import grade_summary

router = APIRouter(tags=["grades"])


@router.post(
    "/courses/{course_id}/grade-categories", response_model=GradeCategoryOut, status_code=status.HTTP_201_CREATED
)
def create_category(course_id: uuid.UUID, body: GradeCategoryIn, db: DB, user: CurrentUser) -> GradeCategory:
    course = access.get_course(db, user, course_id)
    existing = sum((c.weight_percent for c in course.grade_categories), start=0)
    if existing + body.weight_percent > 100:
        raise bad_request(f"Category weights would total {existing + body.weight_percent}%, above 100%")
    c = GradeCategory(course_id=course.id, **body.model_dump())
    db.add(c)
    db.commit()
    return c


@router.get("/courses/{course_id}/grade-categories", response_model=list[GradeCategoryOut])
def list_categories(course_id: uuid.UUID, db: DB, user: CurrentUser) -> list[GradeCategory]:
    return access.get_course(db, user, course_id).grade_categories


@router.patch("/grade-categories/{category_id}", response_model=GradeCategoryOut)
def update_category(category_id: uuid.UUID, body: GradeCategoryIn, db: DB, user: CurrentUser) -> GradeCategory:
    c = access.get_category(db, user, category_id)
    others = sum((x.weight_percent for x in c.course.grade_categories if x.id != c.id), start=0)
    if others + body.weight_percent > 100:
        raise bad_request(f"Category weights would total {others + body.weight_percent}%, above 100%")
    c.name, c.weight_percent = body.name, body.weight_percent
    db.commit()
    return c


@router.delete("/grade-categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    db.delete(access.get_category(db, user, category_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/assignments/{assignment_id}/grade", response_model=GradeOut)
@router.post("/assignments/{assignment_id}/grade", response_model=GradeOut)
def set_grade(assignment_id: uuid.UUID, body: GradeIn, db: DB, user: CurrentUser) -> Grade:
    """Create or replace the single grade for an assignment."""
    a = access.get_assignment(db, user, assignment_id)
    if a.grade:
        a.grade.score_earned, a.grade.score_possible = body.score_earned, body.score_possible
        g = a.grade
    else:
        g = Grade(assignment_id=a.id, **body.model_dump())
        db.add(g)
    db.commit()
    db.refresh(g)
    return g


@router.patch("/grades/{grade_id}", response_model=GradeOut)
def update_grade(grade_id: uuid.UUID, body: GradeIn, db: DB, user: CurrentUser) -> Grade:
    g = access.get_grade(db, user, grade_id)
    g.score_earned, g.score_possible = body.score_earned, body.score_possible
    db.commit()
    return g


@router.delete("/grades/{grade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_grade(grade_id: uuid.UUID, db: DB, user: CurrentUser) -> Response:
    db.delete(access.get_grade(db, user, grade_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/courses/{course_id}/grade-summary", response_model=GradeSummary)
def get_grade_summary(course_id: uuid.UUID, db: DB, user: CurrentUser) -> GradeSummary:
    return grade_summary(db, access.get_course(db, user, course_id))


@router.post("/courses/{course_id}/required-score", response_model=RequiredScoreResponse)
def required_score(
    course_id: uuid.UUID, body: RequiredScoreRequest, db: DB, user: CurrentUser
) -> RequiredScoreResponse:
    summary = grade_summary(db, access.get_course(db, user, course_id))
    needed, ok, msg = grade_calc.required_score(
        summary.current_percent, summary.graded_weight, body.item_weight_percent, body.target_percent
    )
    return RequiredScoreResponse(target_percent=body.target_percent, required_percent=needed, achievable=ok, explanation=msg)
