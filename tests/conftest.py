from __future__ import annotations

import pytest

from app import create_app
from app.config import TestingConfig
from app.extensions import db
from app.models import User
from app.models.enums import (
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    PreferredLanguage,
    SpeakingAbility,
)
from app.models.user import utcnow
from app.services.providers import FakeMailProvider


class CsrfTestingConfig(TestingConfig):
    """Testing config that keeps CSRF on so the token path is exercised."""

    WTF_CSRF_ENABLED = True


@pytest.fixture()
def app():
    app = create_app(TestingConfig)
    fake_mail = FakeMailProvider()
    app.extensions["mail_provider"] = fake_mail
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def csrf_app():
    app = create_app(CsrfTestingConfig)
    app.extensions["mail_provider"] = FakeMailProvider()
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def csrf_client(csrf_app):
    return csrf_app.test_client()


@pytest.fixture()
def mail(app):
    return app.extensions["mail_provider"]


@pytest.fixture()
def user_factory(app):
    def create(
        email="user@example.com",
        password="password123",
        *,
        verified=True,
        onboarded=True,
        name="Test User",
    ):
        user = User(
            email=User.normalize_email(email),
            name=name,
            email_verified_at=utcnow() if verified else None,
            onboarding_completed=onboarded,
            hearing_status=HearingStatus.HEARING if onboarded else None,
            speaking_ability=SpeakingAbility.CAN_SPEAK if onboarded else None,
            preferred_language=PreferredLanguage.ENGLISH if onboarded else None,
            caption_font_size=CaptionFontSize.LARGE,
            caption_position=CaptionPosition.BOTTOM,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return create


@pytest.fixture()
def login(client):
    def perform(email="user@example.com", password="password123"):
        return client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )

    return perform
