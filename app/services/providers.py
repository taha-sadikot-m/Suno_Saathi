"""Provider contracts used by routes and the realtime worker."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class MailProvider(Protocol):
    def send(
        self,
        *,
        to: str,
        subject: str,
        html: str,
        text: str,
        tags: list[dict[str, str]] | None = None,
    ) -> str | None: ...


class TranslationProvider(Protocol):
    def translate(self, text: str, source: str, target: str) -> str: ...


@dataclass(frozen=True)
class SynthesizedAudio:
    content: bytes
    mime_type: str
    sample_rate: int


class TextToSpeechProvider(Protocol):
    def synthesize(self, text: str, language: str) -> SynthesizedAudio: ...


class LiveKitProvider(Protocol):
    async def create_room(self, room_name: str) -> None: ...

    async def delete_room(self, room_name: str) -> None: ...

    def create_participant_token(
        self,
        *,
        room_name: str,
        identity: str,
        name: str,
        metadata: dict,
    ) -> str: ...


class FakeMailProvider:
    """In-memory mail provider used only by tests."""

    def __init__(self) -> None:
        self.outbox: list[dict] = []

    def send(self, **message) -> str:
        self.outbox.append(message)
        return f"fake-email-{len(self.outbox)}"


class FakeTranslationProvider:
    def translate(self, text: str, source: str, target: str) -> str:
        if source == target:
            return text
        return f"[{target}] {text}"


class FakeTextToSpeechProvider:
    def synthesize(self, text: str, language: str) -> SynthesizedAudio:
        return SynthesizedAudio(
            content=f"{language}:{text}".encode(),
            mime_type="audio/pcm",
            sample_rate=24000,
        )
