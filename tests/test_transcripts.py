from __future__ import annotations

import hashlib
import uuid
from datetime import timedelta

from sqlalchemy import select

from app.extensions import db
from app.models import Call, Transcript, TranscriptEntry
from app.models.enums import CallStatus, PreferredLanguage
from app.models.user import utcnow


def _make_call(host, guest):
    call = Call(
        room_name=f"room-{uuid.uuid4()}",
        invite_slug=uuid.uuid4().hex[:12],
        invite_token_hash=hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
        invite_expires_at=utcnow() + timedelta(hours=1),
        host=host,
        guest=guest,
        status=CallStatus.ENDED,
        started_at=utcnow() - timedelta(minutes=3),
        ended_at=utcnow(),
        duration_seconds=180,
        finalized_at=utcnow(),
    )
    call.transcript = Transcript(finalized_at=utcnow())
    db.session.add(call)
    db.session.commit()
    return call


def _login(client, email):
    client.post("/login", data={"email": email, "password": "password123"})


def test_agent_ingest_is_authenticated_idempotent_and_validates_participant(
    client, user_factory, app
):
    with app.app_context():
        host = user_factory(email="host@example.com", name="Host")
        guest = user_factory(email="guest@example.com", name="Guest")
        call = _make_call(host, guest)
        call_id = call.id
        host_id = host.id

    payload = {
        "provider_event_id": "dg-event-1",
        "speaker_id": str(host_id),
        "type": "speech",
        "original_text": "Namaste",
        "original_language": "hi",
        "translated_text": "Hello",
        "translated_language": "en",
        "occurred_at": utcnow().isoformat(),
        "is_final": True,
        "stt_latency_ms": 210.0,
        "translation_latency_ms": 45.0,
    }
    assert client.post(f"/internal/calls/{call_id}/entries", json=payload).status_code == 401
    response = client.post(
        f"/internal/calls/{call_id}/entries",
        json=payload,
        headers={"X-Agent-Secret": "test-agent-secret"},
    )
    assert response.status_code == 200
    second = client.post(
        f"/internal/calls/{call_id}/entries",
        json={**payload, "original_text": "Namaste!"},
        headers={"X-Agent-Secret": "test-agent-secret"},
    )
    assert second.status_code == 200
    assert second.json["id"] == response.json["id"]

    with app.app_context():
        entries = list(db.session.scalars(select(TranscriptEntry)))
        assert len(entries) == 1
        assert entries[0].original_text == "Namaste!"
        assert entries[0].translated_language == PreferredLanguage.ENGLISH


def test_agent_ingest_rejects_nonparticipant(client, user_factory, app):
    with app.app_context():
        host = user_factory(email="host@example.com")
        guest = user_factory(email="guest@example.com")
        outsider = user_factory(email="outsider@example.com")
        call = _make_call(host, guest)
        call_id = call.id
        outsider_id = outsider.id
    response = client.post(
        f"/internal/calls/{call_id}/entries",
        json={
            "provider_event_id": "bad-event",
            "speaker_id": str(outsider_id),
            "type": "speech",
            "original_text": "No",
            "original_language": "en",
            "occurred_at": utcnow().isoformat(),
        },
        headers={"X-Agent-Secret": "test-agent-secret"},
    )
    assert response.status_code == 400


def test_transcript_is_private_and_downloadable(
    client, user_factory, app
):
    with app.app_context():
        host = user_factory(email="host@example.com", name="Host")
        guest = user_factory(email="guest@example.com", name="Guest")
        outsider = user_factory(email="outsider@example.com")
        guest_email = guest.email
        outsider_email = outsider.email
        call = _make_call(host, guest)
        transcript_id = call.transcript.id
        call.transcript.entries.append(
            TranscriptEntry(
                provider_event_id="entry-1",
                sequence=1,
                occurred_at=utcnow(),
                speaker_id=host.id,
                speaker_name=host.name,
                entry_type="SPEECH",
                original_text="Hello",
                original_language="ENGLISH",
                translated_text=None,
                is_final=True,
            )
        )
        db.session.commit()

    _login(client, guest_email)
    view = client.get(f"/transcripts/{transcript_id}")
    assert view.status_code == 200
    assert b"Hello" in view.data
    download = client.get(f"/transcripts/{transcript_id}/download")
    assert download.status_code == 200
    assert b"Hello" in download.data
    client.post("/logout")

    _login(client, outsider_email)
    assert client.get(f"/transcripts/{transcript_id}").status_code == 403
    assert client.get(f"/transcripts/{transcript_id}/download").status_code == 403
