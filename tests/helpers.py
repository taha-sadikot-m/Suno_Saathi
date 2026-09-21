from __future__ import annotations

import hashlib
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from app.extensions import db
from app.models import Call, CallParticipant, Transcript
from app.models.clock import utcnow
from app.models.enums import (
    CallStatus,
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    ParticipantRole,
    PreferredLanguage,
    SpeakingAbility,
)
from app.services.identity import SESSION_KEY


PROFILE = {
    "display_name": "Host User",
    "hearing_status": "hearing",
    "speaking_ability": "can_speak",
    "preferred_language": "en",
    "caption_font_size": "large",
    "caption_position": "bottom",
}


def profile(**overrides):
    data = dict(PROFILE)
    data.update(overrides)
    return data


def create_call(client, **overrides):
    response = client.post("/calls", data=profile(**overrides))
    assert response.status_code == 302
    parsed = urlparse(response.headers["Location"])
    token = parse_qs(parsed.query)["invite_token"][0]
    call_id = uuid.UUID(parsed.path.split("/")[2])
    return call_id, token


def bind_participant(client, call_id, participant_id):
    with client.session_transaction() as sess:
        mapping = dict(sess.get(SESSION_KEY) or {})
        mapping[str(call_id)] = str(participant_id)
        sess[SESSION_KEY] = mapping


def make_call(app, *, host_name="Host", guest_name="Guest", guest=True):
    with app.app_context():
        call = Call(
            room_name=f"room-{uuid.uuid4()}",
            invite_slug=uuid.uuid4().hex[:12],
            invite_token_hash=hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
            invite_expires_at=utcnow() + timedelta(hours=1),
            status=CallStatus.ENDED if guest else CallStatus.WAITING,
            started_at=utcnow() - timedelta(minutes=3) if guest else None,
            ended_at=utcnow() if guest else None,
            duration_seconds=180 if guest else None,
            finalized_at=utcnow() if guest else None,
        )
        call.transcript = Transcript(finalized_at=utcnow() if guest else None)
        db.session.add(call)
        db.session.flush()
        host = CallParticipant(
            call_id=call.id,
            role=ParticipantRole.HOST,
            display_name=host_name,
            hearing_status=HearingStatus.HEARING,
            speaking_ability=SpeakingAbility.CAN_SPEAK,
            preferred_language=PreferredLanguage.ENGLISH,
            caption_font_size=CaptionFontSize.LARGE,
            caption_position=CaptionPosition.BOTTOM,
        )
        db.session.add(host)
        db.session.flush()
        call.host_participant_id = host.id
        guest_row = None
        if guest:
            guest_row = CallParticipant(
                call_id=call.id,
                role=ParticipantRole.GUEST,
                display_name=guest_name,
                hearing_status=HearingStatus.DEAF,
                speaking_ability=SpeakingAbility.CANNOT_SPEAK,
                preferred_language=PreferredLanguage.GUJARATI,
                caption_font_size=CaptionFontSize.LARGE,
                caption_position=CaptionPosition.BOTTOM,
            )
            db.session.add(guest_row)
            db.session.flush()
            call.guest_participant_id = guest_row.id
        db.session.commit()
        return call.id, host.id, guest_row.id if guest_row else None
