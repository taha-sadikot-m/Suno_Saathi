from __future__ import annotations

import re
from urllib.parse import urlparse

from flask_wtf.csrf import generate_csrf, validate_csrf
from sqlalchemy import select

from app.config import Config
from app.extensions import db
from app.models import EmailToken, User
from app.models.enums import EmailTokenPurpose
from app.models.user import utcnow


def _action_path(message: dict) -> str:
    match = re.search(r'href="([^"]+)"', message["html"])
    assert match
    return urlparse(match.group(1)).path


def _csrf_token(html: bytes) -> str:
    match = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "register page did not render a csrf_token field"
    return match.group(1).decode()


def test_auth_pages_share_centered_split_card(client):
    for path in ("/login", "/register", "/verify-email", "/forgot-password"):
        response = client.get(path)
        assert response.status_code == 200
        assert b'class="auth-shell"' in response.data
        assert b'class="auth-card"' in response.data
        assert b'class="auth-card-content"' in response.data
        assert b'class="auth-card-preview"' in response.data


def test_registration_sends_verification_and_stores_hash(client, mail, app):
    response = client.post(
        "/register",
        data={
            "name": "Priya Sharma",
            "email": "PRIYA@example.com",
            "password": "correct-horse",
            "confirm": "correct-horse",
        },
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/verify-email")
    assert len(mail.outbox) == 1

    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "priya@example.com"))
        assert user is not None
        assert user.password_hash != "correct-horse"
        assert user.check_password("correct-horse")
        assert not user.is_verified
        token = db.session.scalar(
            select(EmailToken).where(
                EmailToken.user_id == user.id,
                EmailToken.purpose == EmailTokenPurpose.VERIFY_EMAIL,
            )
        )
        assert token is not None
        assert token.token_hash not in mail.outbox[0]["html"]


def test_duplicate_registration_is_rejected(client, user_factory, mail):
    user_factory(email="priya@example.com")
    response = client.post(
        "/register",
        data={
            "name": "Priya",
            "email": "priya@example.com",
            "password": "password123",
            "confirm": "password123",
        },
    )
    assert response.status_code == 200
    assert b"already exists" in response.data
    assert not mail.outbox


def test_verification_is_single_use_and_starts_onboarding(client, mail, app):
    client.post(
        "/register",
        data={
            "name": "Priya",
            "email": "priya@example.com",
            "password": "password123",
            "confirm": "password123",
        },
    )
    path = _action_path(mail.outbox[0])
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/onboarding")

    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "priya@example.com"))
        assert user.is_verified

    second = client.get(path)
    assert second.status_code == 302
    assert second.headers["Location"].endswith("/verify-email")


def test_unverified_user_cannot_login(client, user_factory):
    user_factory(verified=False, onboarded=False)
    response = client.post(
        "/login",
        data={"email": "user@example.com", "password": "password123"},
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/verify-email")


def test_disabled_user_cannot_log_in(client, user_factory):
    user = user_factory(email="locked@example.com")
    user.disabled_at = utcnow()
    db.session.commit()

    response = client.post(
        "/login",
        data={"email": "locked@example.com", "password": "password123"},
    )
    assert response.status_code == 200
    assert b"Email or password is not correct." in response.data
    assert b"is disabled" not in response.data.lower()
    assert client.get("/dashboard").status_code == 302


def test_login_logout_and_open_redirect_protection(client, user_factory):
    user_factory()
    response = client.post(
        "/login?next=https://evil.example/steal",
        data={"email": "user@example.com", "password": "password123"},
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")
    assert client.get("/dashboard").status_code == 200

    response = client.post("/logout")
    assert response.status_code == 302
    protected = client.get("/dashboard")
    assert protected.status_code == 302
    assert "/login" in protected.headers["Location"]


def test_password_reset_is_generic_single_use_and_changes_hash(
    client, user_factory, mail, app
):
    user_factory()
    missing = client.post(
        "/forgot-password", data={"email": "missing@example.com"}
    )
    assert missing.status_code == 302
    assert len(mail.outbox) == 0

    client.post("/forgot-password", data={"email": "user@example.com"})
    assert len(mail.outbox) == 1
    path = _action_path(mail.outbox[0])
    response = client.post(
        path, data={"password": "new-password-456", "confirm": "new-password-456"}
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")

    with app.app_context():
        user = db.session.scalar(select(User).where(User.email == "user@example.com"))
        assert user.check_password("new-password-456")
        assert user.reset_version == 1

    reused = client.post(
        path, data={"password": "another-password", "confirm": "another-password"}
    )
    assert reused.status_code == 302
    assert reused.headers["Location"].endswith("/forgot-password")


def test_csrf_time_limit_is_seconds_not_timedelta():
    """A timedelta here makes itsdangerous compare int > timedelta and raise."""
    assert isinstance(Config.WTF_CSRF_TIME_LIMIT, int)
    assert not isinstance(Config.WTF_CSRF_TIME_LIMIT, bool)
    assert Config.WTF_CSRF_TIME_LIMIT > 0


def test_csrf_token_validates_under_real_config(csrf_app):
    with csrf_app.test_request_context():
        validate_csrf(generate_csrf())


def test_registration_succeeds_with_csrf_token(csrf_client, csrf_app):
    form = csrf_client.get("/register")
    assert form.status_code == 200
    token = _csrf_token(form.data)

    response = csrf_client.post(
        "/register",
        data={
            "csrf_token": token,
            "name": "Priya Sharma",
            "email": "priya@example.com",
            "password": "correct-horse",
            "confirm": "correct-horse",
        },
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/verify-email")

    with csrf_app.app_context():
        user = db.session.scalar(select(User).where(User.email == "priya@example.com"))
        assert user is not None


def test_registration_rejects_missing_and_bad_csrf_token(csrf_client, csrf_app):
    payload = {
        "name": "Priya Sharma",
        "email": "priya@example.com",
        "password": "correct-horse",
        "confirm": "correct-horse",
    }

    missing = csrf_client.post("/register", data=payload)
    assert missing.status_code == 400

    bad = csrf_client.post("/register", data={**payload, "csrf_token": "not-a-token"})
    assert bad.status_code == 400

    with csrf_app.app_context():
        assert db.session.scalar(
            select(User).where(User.email == "priya@example.com")
        ) is None


def test_recovery_does_not_reveal_account_existence(client, user_factory):
    user_factory()
    existing = client.post(
        "/forgot-password",
        data={"email": "user@example.com"},
        follow_redirects=True,
    )
    missing = client.post(
        "/forgot-password",
        data={"email": "nobody@example.com"},
        follow_redirects=True,
    )
    sentence = b"If an account exists for that email"
    assert sentence in existing.data
    assert sentence in missing.data
