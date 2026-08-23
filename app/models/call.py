from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.enums import CallStatus
from app.models.user import utcnow


class Call(db.Model):
    __tablename__ = "calls"
    __table_args__ = (
        CheckConstraint(
            "guest_user_id IS NULL OR guest_user_id <> host_user_id",
            name="ck_calls_distinct_participants",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    room_name: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    invite_slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    invite_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invite_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    host_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    guest_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[CallStatus] = mapped_column(
        Enum(CallStatus, native_enum=False), default=CallStatus.WAITING, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    host = relationship("User", foreign_keys=[host_user_id], back_populates="hosted_calls")
    guest = relationship(
        "User", foreign_keys=[guest_user_id], back_populates="guest_calls"
    )
    transcript = relationship(
        "Transcript",
        back_populates="call",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def is_participant(self, user_id: uuid.UUID | str) -> bool:
        user_id = str(user_id)
        return str(self.host_user_id) == user_id or (
            self.guest_user_id is not None and str(self.guest_user_id) == user_id
        )

    def other_participant(self, user_id: uuid.UUID | str):
        if str(self.host_user_id) == str(user_id):
            return self.guest
        if self.guest_user_id and str(self.guest_user_id) == str(user_id):
            return self.host
        return None

    def activate(self) -> None:
        if self.status == CallStatus.WAITING and self.guest_user_id:
            self.status = CallStatus.ACTIVE
            self.started_at = self.started_at or utcnow()

    def finish(self, *, cancelled: bool = False) -> None:
        if self.status in {CallStatus.ENDED, CallStatus.CANCELLED}:
            return
        self.status = CallStatus.CANCELLED if cancelled else CallStatus.ENDED
        self.ended_at = utcnow()
        if self.started_at:
            self.duration_seconds = max(
                0, int((self.ended_at - self.started_at).total_seconds())
            )

    @property
    def invite_expired(self) -> bool:
        expires = self.invite_expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return expires <= utcnow()
