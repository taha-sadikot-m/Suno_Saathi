from sqlalchemy import select

from app.extensions import db
from app.models import Call, CallParticipant
from app.models.enums import CaptionFontSize, CaptionPosition, HearingStatus, PreferredLanguage, SpeakingAbility
from tests.helpers import PROFILE, create_call, profile


def test_start_form_renders_five_steps_and_adaptive_room_preview(client):
    import re

    response = client.get("/start")
    assert response.status_code == 200
    assert b"of 5" in response.data
    assert len(re.findall(rb"data-step-panel(?:>|\\s)", response.data)) == 5
    for hook in (
        b"data-room-preview",
        b"data-preview-audio",
        b"data-preview-composer",
        b"data-preview-language-pair",
        b"data-caption-preview",
        b"data-step-announcement",
    ):
        assert hook in response.data


def test_start_persists_all_profile_fields(client, app):
    data = profile(
        display_name="Priya",
        hearing_status="deaf",
        speaking_ability="cannot_speak",
        preferred_language="gu",
        caption_font_size="extra_large",
        caption_position="top",
    )
    response = client.post("/start", data=data)
    assert response.status_code == 302

    with app.app_context():
        call = db.session.scalar(select(Call))
        host = db.session.get(CallParticipant, call.host_participant_id)
        assert host.display_name == "Priya"
        assert host.hearing_status == HearingStatus.DEAF
        assert host.speaking_ability == SpeakingAbility.CANNOT_SPEAK
        assert host.preferred_language == PreferredLanguage.GUJARATI
        assert host.caption_font_size == CaptionFontSize.EXTRA_LARGE
        assert host.caption_position == CaptionPosition.TOP


def test_join_rejects_invalid_language(app):
    host = app.test_client()
    guest = app.test_client()
    _call_id, token = create_call(host)
    response = guest.post(f"/c/{token}", data={**PROFILE, "preferred_language": "fr"})
    assert response.status_code == 200
    with app.app_context():
        call = db.session.scalar(select(Call))
        assert call.guest_participant_id is None
