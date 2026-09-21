from __future__ import annotations

import base64
import hashlib
import json
import time

import jwt
from sqlalchemy import select

from app.extensions import db
from app.models import Call, Transcript
from app.models.enums import CallStatus
from tests.helpers import create_call, profile


def test_create_claim_join_and_end_call(app):
    host = app.test_client()
    guest = app.test_client()
    call_id, token = create_call(host, display_name="Host User")

    waiting = host.get(f"/calls/{call_id}/waiting?invite_token={token}")
    assert waiting.status_code == 200
    assert token.encode() in waiting.data

    invite = guest.get(f"/c/{token}")
    assert invite.status_code == 200
    assert b"Joining Host User" in invite.data
    joined = guest.post(
        f"/c/{token}",
        data=profile(display_name="Guest User", preferred_language="gu"),
    )
    assert joined.status_code == 302
    assert joined.headers["Location"].endswith(f"/calls/{call_id}/active")

    active = guest.get(f"/calls/{call_id}/active")
    assert active.status_code == 200
    assert b"call-config" in active.data
    assert b"Host User" in active.data
    assert b"Guest User" in active.data
    assert b"Gujarati to English" in active.data
    assert b"Priya Sharma" not in active.data

    ended = guest.post(f"/calls/{call_id}/end")
    assert ended.status_code == 302
    assert ended.headers["Location"].endswith(f"/calls/{call_id}/ended")

    with app.app_context():
        call = db.session.get(Call, call_id)
        assert call.status == CallStatus.ENDED
        assert call.guest_participant_id is not None
        assert call.finalized_at is not None
        assert call.transcript.finalized_at is not None


def test_host_cannot_claim_own_invite(app):
    host = app.test_client()
    call_id, token = create_call(host)
    response = host.get(f"/c/{token}")
    assert response.status_code == 302
    assert f"/calls/{call_id}/waiting" in response.headers["Location"]


def test_third_person_cannot_take_claimed_call(app):
    host = app.test_client()
    guest = app.test_client()
    third = app.test_client()
    _call_id, token = create_call(host)
    guest.post(f"/c/{token}", data=profile(display_name="Guest User"))
    assert third.get(f"/c/{token}").status_code == 403


def test_nonparticipant_cannot_open_active_or_ended(app):
    host = app.test_client()
    outsider = app.test_client()
    call_id, token = create_call(host)
    guest = app.test_client()
    guest.post(f"/c/{token}", data=profile(display_name="Guest User"))
    assert outsider.get(f"/calls/{call_id}/active").status_code == 403
    assert outsider.get(f"/calls/{call_id}/ended").status_code == 403


def test_host_can_cancel_waiting_call(app):
    host = app.test_client()
    call_id, _token = create_call(host)
    response = host.post(f"/calls/{call_id}/cancel")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Call, call_id).status == CallStatus.CANCELLED


def test_invalid_livekit_webhook_is_rejected(client):
    response = client.post(
        "/webhooks/livekit",
        data='{"event":"room_finished"}',
        headers={"Authorization": "Bearer invalid"},
    )
    assert response.status_code == 401


def test_valid_livekit_webhook_activates_call(app):
    host = app.test_client()
    guest = app.test_client()
    call_id, token = create_call(host)
    guest.post(f"/c/{token}", data=profile(display_name="Guest User"))
    with app.app_context():
        call = db.session.get(Call, call_id)
        room_name = call.room_name
        guest_id = call.guest_participant_id

    body = json.dumps(
        {
            "event": "participant_joined",
            "room": {"name": room_name},
            "participant": {"identity": str(guest_id)},
        },
        separators=(",", ":"),
    )
    now = int(time.time())
    signature = jwt.encode(
        {
            "iss": "test-key",
            "nbf": now - 5,
            "exp": now + 60,
            "sha256": base64.b64encode(
                hashlib.sha256(body.encode()).digest()
            ).decode(),
        },
        "test-secret-that-is-at-least-32-characters",
        algorithm="HS256",
    )
    response = host.post(
        "/webhooks/livekit",
        data=body,
        content_type="application/json",
        headers={"Authorization": f"Bearer {signature}"},
    )
    assert response.status_code == 204
    with app.app_context():
        call = db.session.get(Call, call_id)
        assert call.status == CallStatus.ACTIVE
        assert call.started_at is not None


def test_call_creation_always_creates_transcript(app):
    host = app.test_client()
    call_id, _token = create_call(host)
    with app.app_context():
        transcript = db.session.scalar(
            select(Transcript).where(Transcript.call_id == call_id)
        )
        assert transcript is not None
