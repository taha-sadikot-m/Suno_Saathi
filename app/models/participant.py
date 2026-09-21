from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.clock import utcnow
from app.models.enums import (
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    ParticipantRole,
    PreferredLanguage,
    SpeakingAbility,
)


class CallParticipant(db.Model):
    __tablename__ = "call_participants"
    __table_args__ = (
        UniqueConstraint("call_id", "role", name="uq_call_participants_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("calls.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[ParticipantRole] = mapped_column(
        Enum(ParticipantRole, native_enum=False)
    )
    display_name: Mapped[str] = mapped_column(String(120))
    hearing_status: Mapped[HearingStatus] = mapped_column(
        Enum(HearingStatus, native_enum=False)
    )
    speaking_ability: Mapped[SpeakingAbility] = mapped_column(
        Enum(SpeakingAbility, native_enum=False)
    )
    preferred_language: Mapped[PreferredLanguage] = mapped_column(
        Enum(PreferredLanguage, native_enum=False)
    )
    caption_font_size: Mapped[CaptionFontSize] = mapped_column(
        Enum(CaptionFontSize, native_enum=False),
        default=CaptionFontSize.LARGE,
    )
    caption_position: Mapped[CaptionPosition] = mapped_column(
        Enum(CaptionPosition, native_enum=False),
        default=CaptionPosition.BOTTOM,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    call = relationship(
        "Call",
        back_populates="participants",
        foreign_keys=[call_id],
    )

    @property
    def name(self) -> str:
        return self.display_name

    @property
    def initials(self) -> str:
        parts = [part for part in self.display_name.split() if part]
        if not parts:
            return "?"
        return "".join(part[0] for part in parts[:2]).upper()
