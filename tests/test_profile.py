import re

from sqlalchemy import select

from app.extensions import db
from app.models import User
from app.models.enums import (
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    PreferredLanguage,
    SpeakingAbility,
)


PROFILE = {
    "hearing_status": "deaf",
    "speaking_ability": "cannot_speak",
    "preferred_language": "hi",
    "caption_font_size": "extra_large",
    "caption_position": "top",
}


def test_onboarding_renders_five_steps_and_adaptive_room_preview(
    client, user_factory, login
):
    user_factory(onboarded=False)
    login()

    response = client.get("/onboarding")

    assert response.status_code == 200
    assert b"of 5" in response.data
    assert len(re.findall(rb"data-step-panel(?:>|\\s)", response.data)) == 5
    assert len(re.findall(rb"data-step-bar(?:>|\\s)", response.data)) == 5
    for hook in (
        b"data-room-preview",
        b"data-preview-audio",
        b"data-preview-composer",
        b"data-preview-language-pair",
        b"data-caption-preview",
        b"data-step-announcement",
    ):
        assert hook in response.data


def test_verified_user_must_complete_onboarding(client, user_factory, login):
    user_factory(onboarded=False)
    login()
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/onboarding" in response.headers["Location"]


def test_onboarding_persists_all_profile_fields(client, user_factory, login, app):
    user_factory(onboarded=False)
    login()
    response = client.post("/onboarding", data=PROFILE)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")

    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "user@example.com"))
        assert user.onboarding_completed
        assert user.hearing_status == HearingStatus.DEAF
        assert user.speaking_ability == SpeakingAbility.CANNOT_SPEAK
        assert user.preferred_language == PreferredLanguage.HINDI
        assert user.caption_font_size == CaptionFontSize.EXTRA_LARGE
        assert user.caption_position == CaptionPosition.TOP


def test_onboarding_rejects_invalid_enum(client, user_factory, login, app):
    user_factory(onboarded=False)
    login()
    invalid = {**PROFILE, "preferred_language": "fr"}
    response = client.post("/onboarding", data=invalid)
    assert response.status_code == 200
    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "user@example.com"))
        assert not user.onboarding_completed


def test_settings_update_profile_and_password(client, user_factory, login, app):
    user_factory()
    login()
    response = client.post(
        "/settings",
        data={
            **PROFILE,
            "current_password": "password123",
            "new_password": "new-password-456",
            "confirm_password": "new-password-456",
        },
    )
    assert response.status_code == 302
    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "user@example.com"))
        assert user.hearing_status == HearingStatus.DEAF
        assert user.check_password("new-password-456")
        assert user.reset_version == 1


def test_settings_requires_current_password(client, user_factory, login, app):
    user_factory()
    login()
    response = client.post(
        "/settings",
        data={
            **PROFILE,
            "current_password": "wrong-password",
            "new_password": "new-password-456",
            "confirm_password": "new-password-456",
        },
    )
    assert response.status_code == 200
    assert b"Current password is incorrect" in response.data
    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "user@example.com"))
        assert user.check_password("password123")


def test_dashboard_uses_database_and_empty_state(client, user_factory, login):
    user_factory()
    login()
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"No calls yet" in response.data
    assert b"0 min" in response.data
