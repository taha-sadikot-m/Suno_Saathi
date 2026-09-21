from __future__ import annotations

from sqlalchemy import select

from app.extensions import db
from app.models import TranscriptEntry
from app.models.clock import utcnow
from app.models.enums import PreferredLanguage
from tests.helpers import bind_participant, make_call


def test_agent_ingest_is_authenticated_idempotent_and_validates_participant(client, app):
    call_id, host_id, _guest_id = make_call(app)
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


def test_agent_ingest_accepts_gujarati(client, app):
    call_id, host_id, guest_id = make_call(app)
    response = client.post(
        f"/internal/calls/{call_id}/entries",
        json={
            "provider_event_id": "gu-event-1",
            "speaker_id": str(guest_id),
            "type": "typed",
            "original_text": "Kem cho",
            "original_language": "gu",
            "translated_text": "Hello",
            "translated_language": "en",
            "occurred_at": utcnow().isoformat(),
            "is_final": True,
        },
        headers={"X-Agent-Secret": "test-agent-secret"},
    )
    assert response.status_code == 200
    with app.app_context():
        entry = db.session.scalar(select(TranscriptEntry))
        assert entry.original_language == PreferredLanguage.GUJARATI


def test_agent_ingest_rejects_nonparticipant(client, app):
    call_id, _host_id, _guest_id = make_call(app)
    other_call_id, outsider_id, _ = make_call(app, host_name="Outsider")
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
    assert other_call_id


def test_transcript_is_private_and_downloadable(app):
    call_id, host_id, guest_id = make_call(app)
    with app.app_context():
        from app.models import Call

        call = db.session.get(Call, call_id)
        transcript_id = call.transcript.id
        call.transcript.entries.append(
            TranscriptEntry(
                provider_event_id="entry-1",
                sequence=1,
                occurred_at=utcnow(),
                speaker_id=host_id,
                speaker_name="Host",
                entry_type="SPEECH",
                original_text="Hello",
                original_language="ENGLISH",
                translated_text=None,
                is_final=True,
            )
        )
        db.session.commit()

    guest = app.test_client()
    bind_participant(guest, call_id, guest_id)
    view = guest.get(f"/transcripts/{transcript_id}")
    assert view.status_code == 200
    assert b"Hello" in view.data
    download = guest.get(f"/transcripts/{transcript_id}/download")
    assert download.status_code == 200
    assert b"Hello" in download.data

    outsider = app.test_client()
    assert outsider.get(f"/transcripts/{transcript_id}").status_code == 403
    assert outsider.get(f"/transcripts/{transcript_id}/download").status_code == 403
