from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import Boolean, DateTime, Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import bcrypt, db
from app.models.enums import (
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    PreferredLanguage,
    SpeakingAbility,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120))

    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)

    hearing_status: Mapped[HearingStatus | None] = mapped_column(
        Enum(HearingStatus, native_enum=False), nullable=True
    )
    speaking_ability: Mapped[SpeakingAbility | None] = mapped_column(
        Enum(SpeakingAbility, native_enum=False), nullable=True
    )
    preferred_language: Mapped[PreferredLanguage | None] = mapped_column(
        Enum(PreferredLanguage, native_enum=False), nullable=True
    )
    caption_font_size: Mapped[CaptionFontSize] = mapped_column(
        Enum(CaptionFontSize, native_enum=False),
        default=CaptionFontSize.LARGE,
    )
    caption_position: Mapped[CaptionPosition] = mapped_column(
        Enum(CaptionPosition, native_enum=False),
        default=CaptionPosition.BOTTOM,
    )

    reset_version: Mapped[int] = mapped_column(default=0)
    disabled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    # passive_deletes defers to the FK rules in the migration (host CASCADE,
    # guest SET NULL); without it the ORM nulls the NOT NULL host_user_id.
    hosted_calls = relationship(
        "Call",
        foreign_keys="Call.host_user_id",
        back_populates="host",
        passive_deletes=True,
    )
    guest_calls = relationship(
        "Call",
        foreign_keys="Call.guest_user_id",
        back_populates="guest",
        passive_deletes=True,
    )
    email_tokens = relationship(
        "EmailToken", back_populates="user", cascade="all, delete-orphan"
    )

    @staticmethod
    def normalize_email(value: str) -> str:
        return value.strip().casefold()

    def set_password(self, password: str) -> None:
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password: str) -> bool:
        return bcrypt.check_password_hash(self.password_hash, password)

    @property
    def is_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def is_disabled(self) -> bool:
        return self.disabled_at is not None

    @property
    def initials(self) -> str:
        parts = [part for part in self.name.split() if part]
        if not parts:
            return "?"
        return "".join(part[0] for part in parts[:2]).upper()

    def get_id(self) -> str:
        return str(self.id)
