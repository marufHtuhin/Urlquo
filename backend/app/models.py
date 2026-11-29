"""SQLAlchemy models for Urlquo (SQLAlchemy 2.x typed style)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # Deactivated accounts cannot log in and their existing tokens are rejected.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Admins can manage users/links via /api/admin/* (see routers/admin.py).
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Set whenever the password is changed or reset (truncated to whole
    # seconds); JWTs issued before it are rejected (see deps.py).
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    links: Mapped[list["Link"]] = relationship("Link", back_populates="owner", cascade="all, delete-orphan")
    reset_tokens: Mapped[list["PasswordResetToken"]] = relationship(
        "PasswordResetToken", back_populates="user", cascade="all, delete-orphan"
    )


class PasswordResetToken(Base):
    """One row per forgot-password request. Only the sha256 hex digest of
    the 6-digit OTP is stored, never the OTP itself. ``attempts`` caps
    wrong guesses at 5 (the row is then marked used); ``used`` marks
    consumed / superseded / locked rows."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="reset_tokens")


class Link(Base):
    __tablename__ = "links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    max_clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    click_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    seller_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    seller_price_bdt: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    seller_bkash: Mapped[str | None] = mapped_column(String(32), nullable=True)
    seller_whatsapp: Mapped[str | None] = mapped_column(String(32), nullable=True)
    seller_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    owner: Mapped["User"] = relationship("User", back_populates="links")
    clicks: Mapped[list["Click"]] = relationship("Click", back_populates="link", cascade="all, delete-orphan")

    @property
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        exp = self.expires_at
        if exp.tzinfo is not None:
            exp = exp.astimezone(timezone.utc).replace(tzinfo=None)
        return datetime.now(timezone.utc).replace(tzinfo=None) >= exp

    @property
    def is_click_limit_reached(self) -> bool:
        return self.max_clicks is not None and self.click_count >= self.max_clicks


class Click(Base):
    __tablename__ = "clicks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    link_id: Mapped[int] = mapped_column(Integer, ForeignKey("links.id", ondelete="CASCADE"), nullable=False, index=True)
    clicked_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    referrer: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    device: Mapped[str] = mapped_column(String(32), default="Desktop", nullable=False)
    browser: Mapped[str] = mapped_column(String(32), default="Other", nullable=False)
    os: Mapped[str] = mapped_column(String(32), default="Other", nullable=False)
    country: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)

    link: Mapped["Link"] = relationship("Link", back_populates="clicks")
