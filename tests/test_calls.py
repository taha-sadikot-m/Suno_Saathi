from __future__ import annotations

import base64
import hashlib
import json
import time
import uuid
from urllib.parse import parse_qs, urlparse

import jwt
from sqlalchemy import select

from app.extensions import db
from app.models import Call, Transcript
from app.models.enums import CallStatus


def _login(client, email, password="password123"):
    return client.post("/login", data={"email": email, "password": password})


def _logout(client):
    return client.post("/logout")


def _create_call(client):
    response = client.post("/calls")
    assert response.status_code == 302
    parsed = urlparse(response.headers["Location"])
    token = parse_qs(parsed.query)["invite_token"][0]
    call_id = uuid.UUID(parsed.path.split("/")[2])
    return call_id, token


def test_create_claim_join_and_end_call(client, user_factory, app):
    host = user_factory(email="host@example.com", name="Host User")
    guest = user_factory(email="guest@example.com", name="Guest User")
    _login(client, host.email)
    call_id, token = _create_call(client)

    waiting = client.get(f"/calls/{call_id}/waiting?invite_token={token}")
    assert waiting.status_code == 200
    assert token.encode() in waiting.data

    _logout(client)
    _login(client, guest.email)
    invite = client.get(f"/c/{token}")
    assert invite.status_code == 200
    assert b"Host User is waiting" in invite.data
    joined = client.post(f"/c/{token}")
    assert joined.status_code == 302
    assert joined.headers["Location"].endswith(f"/calls/{call_id}/active")

    active = client.get(f"/calls/{call_id}/active")
    assert active.status_code == 200
    assert b"call-config" in active.data
    assert b"Host User" in active.data

    ended = client.post(f"/calls/{call_id}/end")
    assert ended.status_code == 302
    assert ended.headers["Location"].endswith(f"/calls/{call_id}/ended")

    with app.app_context():
        call = db.session.get(Call, call_id)
        assert call.status == CallStatus.ENDED
        assert call.guest_user_id == guest.id
        assert call.finalized_at is not None
        assert call.transcript.finalized_at is not None


def test_host_cannot_claim_own_invite(client, user_factory, app):
    host = user_factory(email="host@example.com")
    _login(client, host.email)
    call_id, token = _create_call(client)
    response = client.get(f"/c/{token}")
    assert response.status_code == 302
    assert f"/calls/{call_id}/waiting" in response.headers["Location"]


def test_third_user_cannot_take_claimed_call(client, user_factory):
    host = user_factory(email="host@example.com")
    guest = user_factory(email="guest@example.com")
    third = user_factory(email="third@example.com")
    _login(client, host.email)
    _call_id, token = _create_call(client)
    _logout(client)
    _login(client, guest.email)
    client.post(f"/c/{token}")
    _logout(client)
    _login(client, third.email)
    assert client.get(f"/c/{token}").status_code == 403


def test_nonparticipant_cannot_open_active_or_ended(client, user_factory, app):
    host = user_factory(email="host@example.com")
    outsider = user_factory(email="outsider@example.com")
    _login(client, host.email)
    call_id, _token = _create_call(client)
    _logout(client)
    _login(client, outsider.email)
    assert client.get(f"/calls/{call_id}/active").status_code == 403
    assert client.get(f"/calls/{call_id}/ended").status_code == 403


def test_host_can_cancel_waiting_call(client, user_factory, app):
    host = user_factory(email="host@example.com")
    _login(client, host.email)
    call_id, _token = _create_call(client)
    response = client.post(f"/calls/{call_id}/cancel")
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


def test_valid_livekit_webhook_activates_call(client, user_factory, app):
    host = user_factory(email="host@example.com")
    guest = user_factory(email="guest@example.com")
    _login(client, host.email)
    call_id, token = _create_call(client)
    _logout(client)
    _login(client, guest.email)
    client.post(f"/c/{token}")
    with app.app_context():
        room_name = db.session.get(Call, call_id).room_name

    body = json.dumps(
        {
            "event": "participant_joined",
            "room": {"name": room_name},
            "participant": {"identity": str(guest.id)},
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
    response = client.post(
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


def test_call_creation_always_creates_transcript(client, user_factory, app):
    host = user_factory(email="host@example.com")
    _login(client, host.email)
    call_id, _token = _create_call(client)
    with app.app_context():
        transcript = db.session.scalar(
            select(Transcript).where(Transcript.call_id == call_id)
        )
        assert transcript is not None
