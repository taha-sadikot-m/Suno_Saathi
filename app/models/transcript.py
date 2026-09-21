from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.clock import utcnow
from app.models.enums import PreferredLanguage, TranscriptEntryType


class Transcript(db.Model):
    __tablename__ = "transcripts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("calls.id", ondelete="CASCADE"), unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    finalized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    call = relationship("Call", back_populates="transcript")
    entries = relationship(
        "TranscriptEntry",
        back_populates="transcript",
        cascade="all, delete-orphan",
        order_by="TranscriptEntry.sequence",
    )


class TranscriptEntry(db.Model):
    __tablename__ = "transcript_entries"
    __table_args__ = (
        UniqueConstraint(
            "transcript_id", "provider_event_id", name="uq_transcript_provider_event"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcripts.id", ondelete="CASCADE"), index=True
    )
    provider_event_id: Mapped[str] = mapped_column(String(180))
    sequence: Mapped[int] = mapped_column(Integer, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    speaker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("call_participants.id", ondelete="CASCADE"), index=True
    )
    speaker_name: Mapped[str] = mapped_column(String(120))
    entry_type: Mapped[TranscriptEntryType] = mapped_column(
        Enum(TranscriptEntryType, native_enum=False)
    )
    original_text: Mapped[str] = mapped_column(Text)
    original_language: Mapped[PreferredLanguage] = mapped_column(
        Enum(PreferredLanguage, native_enum=False)
    )
    translated_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_language: Mapped[PreferredLanguage | None] = mapped_column(
        Enum(PreferredLanguage, native_enum=False), nullable=True
    )
    is_final: Mapped[bool] = mapped_column(Boolean, default=True)
    stt_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    translation_latency_ms: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    tts_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    transcript = relationship("Transcript", back_populates="entries")
    speaker = relationship("CallParticipant")
