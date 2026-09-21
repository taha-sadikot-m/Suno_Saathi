from __future__ import annotations

import hmac
import uuid
from datetime import datetime, timezone

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    jsonify,
    render_template,
    request,
    stream_with_context,
)
from sqlalchemy import func, select

from app.extensions import csrf, db, limiter
from app.models import Call, CallParticipant, Transcript, TranscriptEntry
from app.models.enums import PreferredLanguage, TranscriptEntryType
from app.services.identity import participant_id_for, session_participant_ids

bp = Blueprint("transcripts", __name__)


def _private_transcript(transcript_id: uuid.UUID) -> tuple[Transcript, CallParticipant]:
    transcript = db.session.get(Transcript, transcript_id)
    if not transcript:
        abort(404)
    participant_id = participant_id_for(transcript.call_id)
    if participant_id is None or not transcript.call.is_participant(participant_id):
        abort(403)
    person = db.session.get(CallParticipant, participant_id)
    if person is None:
        abort(403)
    return transcript, person


def _display_entry(entry: TranscriptEntry, person: CallParticipant) -> dict:
    preferred = person.preferred_language
    translated_is_preferred = (
        entry.translated_text
        and entry.translated_language == preferred
    )
    primary = entry.translated_text if translated_is_preferred else entry.original_text
    secondary = entry.original_text if translated_is_preferred else entry.translated_text
    return {
        "timestamp": entry.occurred_at.astimezone(timezone.utc).strftime("%H:%M:%S"),
        "speaker_name": entry.speaker_name,
        "own": entry.speaker_id == person.id,
        "type": entry.entry_type.value,
        "original_text": primary,
        "original_language": preferred.value if translated_is_preferred else entry.original_language.value,
        "translated_text": secondary,
        "translated_language": (
            entry.original_language.value
            if translated_is_preferred
            else entry.translated_language.value
            if entry.translated_language
            else None
        ),
    }


def _transcript_view(transcript: Transcript, person: CallParticipant) -> dict:
    call = transcript.call
    other = call.other_participant(person.id)
    started = call.started_at or call.created_at
    duration = call.duration_seconds or 0
    return {
        "id": str(transcript.id),
        "other_name": other.name if other else "Guest",
        "other_initials": other.initials if other else "—",
        "date": started.strftime("%d %b %Y"),
        "duration": f"{duration // 60} min {duration % 60:02d} sec",
        "language_pair": (
            f"{person.preferred_language.value.upper()} to "
            f"{other.preferred_language.value.upper()}"
            if other
            else "—"
        ),
        "entries": [
            _display_entry(entry, person)
            for entry in transcript.entries
            if entry.is_final
        ],
    }


@bp.get("/transcripts/<uuid:transcript_id>")
def view(transcript_id: uuid.UUID):
    transcript, person = _private_transcript(transcript_id)
    other_ids = [
        item
        for item in session_participant_ids()
        if item != person.id
    ]
    calls = []
    if other_ids:
        other_transcripts = list(
            db.session.scalars(
                select(Transcript)
                .join(Call, Transcript.call_id == Call.id)
                .where(
                    Transcript.id != transcript.id,
                    Call.host_participant_id.in_(other_ids)
                    | Call.guest_participant_id.in_(other_ids),
                )
                .order_by(Transcript.created_at.desc())
                .limit(5)
            )
        )
        for item in other_transcripts:
            viewer_id = participant_id_for(item.call_id)
            other = item.call.other_participant(viewer_id) if viewer_id else None
            calls.append(
                {
                    "transcript_id": str(item.id),
                    "other_name": other.name if other else "Guest",
                    "date": item.created_at.strftime("%d %b %Y"),
                }
            )
    return render_template(
        "pages/transcript.html",
        user=person,
        active_nav="transcripts",
        transcript=_transcript_view(transcript, person),
        calls=calls,
    )


@bp.get("/transcripts/<uuid:transcript_id>/download")
def download(transcript_id: uuid.UUID):
    transcript, person = _private_transcript(transcript_id)
    view_data = _transcript_view(transcript, person)

    @stream_with_context
    def generate():
        yield f"Suno Saathi transcript — {view_data['other_name']}\n"
        yield f"Date: {view_data['date']}   Duration: {view_data['duration']}\n\n"
        for entry in view_data["entries"]:
            yield (
                f"[{entry['timestamp']}] {entry['speaker_name']} "
                f"({entry['type']})\n"
            )
            yield f"{entry['original_text']}\n"
            if entry["translated_text"]:
                yield f"  Original/translation: {entry['translated_text']}\n"
            yield "\n"

    return Response(
        generate(),
        mimetype="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="suno-saathi-{transcript.id}.txt"'
            )
        },
    )


def _agent_authorized() -> bool:
    supplied = request.headers.get("X-Agent-Secret", "")
    expected = current_app.config["INTERNAL_AGENT_SECRET"]
    return bool(expected) and hmac.compare_digest(supplied, expected)


@bp.post("/internal/calls/<uuid:call_id>/entries")
@csrf.exempt
@limiter.exempt
def ingest_entry(call_id: uuid.UUID):
    if not _agent_authorized():
        abort(401)
    call = db.session.get(Call, call_id)
    if not call or not call.transcript:
        abort(404)

    payload = request.get_json(silent=True) or {}
    required = {
        "provider_event_id",
        "speaker_id",
        "type",
        "original_text",
        "original_language",
        "occurred_at",
    }
    if not required.issubset(payload):
        return jsonify({"error": "missing_fields"}), 400
    try:
        speaker_id = uuid.UUID(payload["speaker_id"])
        if not call.is_participant(speaker_id):
            raise ValueError("speaker is not a participant")
        entry_type = TranscriptEntryType(payload["type"])
        original_language = PreferredLanguage(payload["original_language"])
        translated_language = (
            PreferredLanguage(payload["translated_language"])
            if payload.get("translated_language")
            else None
        )
        occurred_at = datetime.fromisoformat(
            payload["occurred_at"].replace("Z", "+00:00")
        )
    except (ValueError, TypeError, KeyError):
        return jsonify({"error": "invalid_payload"}), 400

    entry = db.session.scalar(
        select(TranscriptEntry).where(
            TranscriptEntry.transcript_id == call.transcript.id,
            TranscriptEntry.provider_event_id == payload["provider_event_id"],
        )
    )
    if entry is None:
        sequence = (
            db.session.scalar(
                select(func.coalesce(func.max(TranscriptEntry.sequence), 0)).where(
                    TranscriptEntry.transcript_id == call.transcript.id
                )
            )
            + 1
        )
        speaker = db.session.get(CallParticipant, speaker_id)
        entry = TranscriptEntry(
            transcript=call.transcript,
            provider_event_id=payload["provider_event_id"],
            sequence=sequence,
            occurred_at=occurred_at,
            speaker_id=speaker_id,
            speaker_name=speaker.name,
            entry_type=entry_type,
            original_text=payload["original_text"].strip(),
            original_language=original_language,
        )
        db.session.add(entry)

    entry.original_text = payload["original_text"].strip()
    entry.translated_text = (
        payload.get("translated_text", "").strip() or None
    )
    entry.translated_language = translated_language
    entry.is_final = bool(payload.get("is_final", True))
    entry.stt_latency_ms = payload.get("stt_latency_ms")
    entry.translation_latency_ms = payload.get("translation_latency_ms")
    entry.tts_latency_ms = payload.get("tts_latency_ms")
    db.session.commit()
    return jsonify({"id": str(entry.id), "sequence": entry.sequence}), 200
