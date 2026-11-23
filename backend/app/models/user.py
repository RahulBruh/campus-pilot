from sqlalchemy import Boolean, String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import Timestamps, UUIDPk


class User(UUIDPk, Timestamps, Base):
    __tablename__ = "users"

    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # Throwaway sandbox accounts created by POST /auth/demo; deleted after demo_account_ttl_hours.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)

    courses: Mapped[list["Course"]] = relationship(back_populates="user", cascade="all, delete-orphan")  # noqa: F821
