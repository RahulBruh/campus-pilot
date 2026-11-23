"""Public demo support: throwaway seeded sandbox accounts and AI call caps."""

import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AIUsageEvent, Document, User
from app.security import hash_password
from app.services import documents as doc_service

log = logging.getLogger(__name__)


def _too_many(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)


def delete_expired_demo_users(db: Session) -> int:
    cutoff = datetime.now(UTC) - timedelta(hours=get_settings().demo_account_ttl_hours)
    users = list(db.scalars(select(User).where(User.is_demo.is_(True), User.created_at < cutoff).limit(100)))
    for u in users:
        keys = list(db.scalars(select(Document.file_url).where(Document.uploaded_by == u.id)))
        db.delete(u)
        db.commit()
        for k in keys:
            doc_service.delete_file(k)
    return len(users)


def create_demo_user(db: Session) -> User:
    from app.seed import populate  # seed imports services; keep the import local

    s = get_settings()
    if not s.demo_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demo accounts are disabled")
    try:
        delete_expired_demo_users(db)
    except Exception:  # noqa: BLE001 - cleanup must never block a visitor
        db.rollback()
        log.exception("Demo cleanup failed")

    since = datetime.now(UTC) - timedelta(days=1)
    created_today = db.scalar(
        select(func.count()).select_from(User).where(User.is_demo.is_(True), User.created_at >= since)
    )
    if created_today >= s.demo_accounts_per_day:
        raise _too_many("The demo is busy right now. Please try again later.")

    user = User(
        name="Demo Student",
        email=f"demo-{secrets.token_hex(6)}@demo.campuspilot.dev",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        is_demo=True,
    )
    db.add(user)
    db.flush()
    populate(db, user)
    return user


def check_ai_quota(db: Session, user: User, endpoint: str) -> None:
    """Raise 429 if this request would exceed a cap; otherwise record it."""
    s = get_settings()
    since = datetime.now(UTC) - timedelta(days=1)
    if s.ai_calls_per_day:
        total = db.scalar(select(func.count()).select_from(AIUsageEvent).where(AIUsageEvent.created_at >= since))
        if total >= s.ai_calls_per_day:
            raise _too_many("The AI assistant has reached its daily limit. Please try again tomorrow.")
    if user.is_demo:
        mine = db.scalar(select(func.count()).select_from(AIUsageEvent).where(AIUsageEvent.user_id == user.id))
        if mine >= s.demo_ai_calls_per_user:
            raise _too_many(
                f"Demo accounts get {s.demo_ai_calls_per_user} AI requests. "
                "Run CampusPilot locally for unlimited use."
            )
    db.add(AIUsageEvent(user_id=user.id, endpoint=endpoint))
    db.commit()
