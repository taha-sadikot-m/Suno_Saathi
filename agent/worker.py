"""LiveKit worker for captions, translation, and typed-response TTS."""

from __future__ import annotations

import asyncio
import io
import json
import os
import time
import uuid
import wave
from collections import defaultdict, deque
from datetime import datetime, timezone

import aiohttp
from dotenv import load_dotenv
from livekit import agents, rtc
from livekit.agents import stt
from livekit.plugins import deepgram
from pydantic import ValidationError

from agent.schemas import TypedMessagePacket
from app.models.enums import DEEPGRAM_LANGUAGES
from app.services.google_cloud import (
    GoogleTextToSpeechProvider,
    GoogleTranslationProvider,
)

load_dotenv()

# Hosts that only run web services (Render's free tier) require a bound port,
# so hand PORT to the agent's own health server. Left unset locally, the CLI
# picks its own default.
_health_port = os.getenv("PORT")
server = (
    agents.AgentServer(port=int(_health_port)) if _health_port else agents.AgentServer()
)


def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class CallPipeline:
    def __init__(self, ctx: agents.JobContext) -> None:
        self.ctx = ctx
        self.room = ctx.room
        self.translation = GoogleTranslationProvider(os.environ["GOOGLE_CLOUD_PROJECT"])
        self.tts = GoogleTextToSpeechProvider()
        self.api_base = os.environ["INTERNAL_API_BASE_URL"].rstrip("/")
        self.agent_secret = os.environ["INTERNAL_AGENT_SECRET"]
        self.tasks: set[asyncio.Task] = set()
        self.tts_sources: dict[str, rtc.AudioSource] = {}
        self.track_tasks: dict[str, asyncio.Task] = {}
        self.typed_message_times: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def metadata(participant) -> dict:
        try:
            return json.loads(participant.metadata or "{}")
        except json.JSONDecodeError:
            return {}

    def other_participant(self, identity: str):
        return next(
            (
                participant
                for participant in self.room.remote_participants.values()
                if participant.identity != identity
            ),
            None,
        )

    async def send_packet(
        self, topic: str, payload: dict, destination_identity: str
    ) -> None:
        await self.room.local_participant.publish_data(
            json.dumps(payload, separators=(",", ":")).encode(),
            reliable=True,
            destination_identities=[destination_identity],
            topic=topic,
        )

    async def persist(self, call_id: str, payload: dict) -> None:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.api_base}/internal/calls/{call_id}/entries",
                json=payload,
                headers={"X-Agent-Secret": self.agent_secret},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status >= 300:
                    body = await response.text()
                    raise RuntimeError(
                        f"Transcript persistence failed ({response.status}): {body}"
                    )

    async def translate(
        self, text: str, source: str, target: str
    ) -> tuple[str, float | None]:
        if source == target:
            return text, None
        started = time.perf_counter()
        result = await asyncio.to_thread(
            self.translation.translate, text, source, target
        )
        return result, (time.perf_counter() - started) * 1000

    def start_track(
        self, track: rtc.Track, participant: rtc.RemoteParticipant
    ) -> None:
        if track.kind != rtc.TrackKind.KIND_AUDIO or track.sid in self.track_tasks:
            return
        task = asyncio.create_task(self.transcribe_track(track, participant))
        self.track_tasks[track.sid] = task
        task.add_done_callback(lambda _task: self.track_tasks.pop(track.sid, None))

    async def transcribe_track(
        self, track: rtc.Track, participant: rtc.RemoteParticipant
    ) -> None:
        speaker = self.metadata(participant)
        source_language = speaker.get("preferred_language", "en")
        deepgram_language = DEEPGRAM_LANGUAGES.get(source_language, "en-US")
        speech_stream = deepgram.STT(
            model="nova-3",
            language=deepgram_language,
            interim_results=True,
            smart_format=True,
            no_delay=True,
        ).stream()
        audio_stream = rtc.AudioStream(
            track, sample_rate=16000, num_channels=1, frame_size_ms=20
        )

        async def feed_audio() -> None:
            try:
                async for event in audio_stream:
                    speech_stream.push_frame(event.frame)
            finally:
                speech_stream.end_input()

        feeder = asyncio.create_task(feed_audio())
        utterance_id: str | None = None
        try:
            async for event in speech_stream:
                if event.type == stt.SpeechEventType.START_OF_SPEECH:
                    utterance_id = f"stt-{uuid.uuid4()}"
                    continue
                if event.type not in {
                    stt.SpeechEventType.INTERIM_TRANSCRIPT,
                    stt.SpeechEventType.FINAL_TRANSCRIPT,
                }:
                    continue
                if not event.alternatives:
                    continue
                text = event.alternatives[0].text.strip()
                if not text:
                    continue
                receiver = self.other_participant(participant.identity)
                if receiver is None:
                    continue
                receiver_meta = self.metadata(receiver)
                call_id = speaker.get("call_id") or receiver_meta.get("call_id")
                target_language = receiver_meta.get("preferred_language", source_language)
                translated, translation_ms = await self.translate(
                    text, source_language, target_language
                )
                final = event.type == stt.SpeechEventType.FINAL_TRANSCRIPT
                event_id = utterance_id or f"stt-{uuid.uuid4()}"
                occurred_at = utc_iso()
                packet = {
                    "version": 1,
                    "callId": call_id,
                    "eventId": event_id,
                    "speakerId": participant.identity,
                    "speakerName": participant.name or "Participant",
                    "text": translated,
                    "originalText": text,
                    "originalLanguage": source_language,
                    "translatedLanguage": (
                        target_language if target_language != source_language else None
                    ),
                    "isFinal": final,
                    "occurredAt": occurred_at,
                    "type": "speech",
                }
                await self.send_packet("caption", packet, receiver.identity)
                if final and call_id:
                    await self.persist(
                        call_id,
                        {
                            "provider_event_id": event_id,
                            "speaker_id": participant.identity,
                            "type": "speech",
                            "original_text": text,
                            "original_language": source_language,
                            "translated_text": (
                                translated
                                if target_language != source_language
                                else None
                            ),
                            "translated_language": (
                                target_language
                                if target_language != source_language
                                else None
                            ),
                            "occurred_at": occurred_at,
                            "is_final": True,
                            "translation_latency_ms": translation_ms,
                        },
                    )
                if final:
                    utterance_id = None
        finally:
            feeder.cancel()
            await speech_stream.aclose()
            await audio_stream.aclose()

    async def publish_tts(
        self, target_identity: str, text: str, language: str
    ) -> float:
        started = time.perf_counter()
        audio = await asyncio.to_thread(self.tts.synthesize, text, language)
        source = self.tts_sources.get(target_identity)
        if source is None:
            source = rtc.AudioSource(audio.sample_rate, 1)
            track = rtc.LocalAudioTrack.create_audio_track(
                f"tts:{target_identity}", source
            )
            await self.room.local_participant.publish_track(track)
            self.tts_sources[target_identity] = source

        with wave.open(io.BytesIO(audio.content), "rb") as wav:
            sample_rate = wav.getframerate()
            channels = wav.getnchannels()
            frame_samples = max(1, sample_rate // 50)
            while chunk := wav.readframes(frame_samples):
                await source.capture_frame(
                    rtc.AudioFrame(
                        chunk,
                        sample_rate=sample_rate,
                        num_channels=channels,
                        samples_per_channel=len(chunk) // (2 * channels),
                    )
                )
        return (time.perf_counter() - started) * 1000

    async def handle_typed_message(self, packet: rtc.DataPacket) -> None:
        participant = packet.participant
        if participant is None or packet.topic != "typed_message":
            return
        try:
            payload = TypedMessagePacket.model_validate_json(packet.data)
        except ValidationError:
            return
        sender = self.metadata(participant)
        if (
            sender.get("speaking_ability") != "cannot_speak"
        ):
            return
        text = payload.text.strip()
        if not text or len(text) > 300:
            await self.send_packet(
                "typed_status",
                {
                    "version": 1,
                    "callId": str(payload.call_id),
                    "message": "Message must be between 1 and 300 characters.",
                },
                participant.identity,
            )
            return
        now = time.monotonic()
        recent = self.typed_message_times[participant.identity]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= 10:
            await self.send_packet(
                "typed_status",
                {
                    "version": 1,
                    "callId": str(payload.call_id),
                    "message": "Too many messages. Wait a moment and try again.",
                },
                participant.identity,
            )
            return
        recent.append(now)
        receiver = self.other_participant(participant.identity)
        if receiver is None:
            return
        receiver_meta = self.metadata(receiver)
        source_language = sender.get("preferred_language", "en")
        target_language = receiver_meta.get("preferred_language", source_language)
        translated, translation_ms = await self.translate(
            text, source_language, target_language
        )
        tts_ms = await self.publish_tts(receiver.identity, translated, target_language)
        event_id = str(payload.event_id)
        occurred_at = payload.sent_at.astimezone(timezone.utc).isoformat().replace(
            "+00:00", "Z"
        )
        call_id = str(payload.call_id)

        caption = {
            "version": 1,
            "callId": call_id,
            "eventId": event_id,
            "speakerId": participant.identity,
            "speakerName": participant.name or "Participant",
            "text": translated,
            "originalText": text,
            "originalLanguage": source_language,
            "translatedLanguage": (
                target_language if target_language != source_language else None
            ),
            "isFinal": True,
            "occurredAt": occurred_at,
            "type": "typed",
        }
        await self.send_packet("caption", caption, receiver.identity)
        await self.send_packet(
            "typed_status",
            {
                "version": 1,
                "callId": call_id,
                "eventId": event_id,
                "message": "Message spoken",
            },
            participant.identity,
        )
        await self.persist(
            call_id,
            {
                "provider_event_id": event_id,
                "speaker_id": participant.identity,
                "type": "typed",
                "original_text": text,
                "original_language": source_language,
                "translated_text": (
                    translated if target_language != source_language else None
                ),
                "translated_language": (
                    target_language if target_language != source_language else None
                ),
                "occurred_at": occurred_at,
                "is_final": True,
                "translation_latency_ms": translation_ms,
                "tts_latency_ms": tts_ms,
            },
        )

    async def run(self) -> None:
        self.room.on(
            "track_subscribed",
            lambda track, _publication, participant: self.start_track(
                track, participant
            ),
        )

        def on_data(packet: rtc.DataPacket) -> None:
            task = asyncio.create_task(self.handle_typed_message(packet))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)

        self.room.on("data_received", on_data)
        for participant in self.room.remote_participants.values():
            for publication in participant.track_publications.values():
                if publication.track:
                    self.start_track(publication.track, participant)
        await asyncio.Future()


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext) -> None:
    await ctx.connect(auto_subscribe=agents.AutoSubscribe.AUDIO_ONLY)
    pipeline = CallPipeline(ctx)
    await pipeline.run()


if __name__ == "__main__":
    agents.cli.run_app(server)
