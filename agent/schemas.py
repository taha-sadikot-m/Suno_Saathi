"""Versioned LiveKit data packet schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TypedMessagePacket(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    version: Literal[1]
    call_id: UUID = Field(alias="callId")
    event_id: UUID = Field(alias="eventId")
    type: Literal["typed_message"]
    text: str = Field(min_length=1, max_length=300)
    sent_at: datetime = Field(alias="sentAt")
