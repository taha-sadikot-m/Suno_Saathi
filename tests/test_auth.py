from __future__ import annotations

import re
from urllib.parse import urlparse

from flask_wtf.csrf import generate_csrf, validate_csrf

from app.config import Config
from app.extensions import db
from app.models import Call, CallParticipant
from tests.helpers import PROFILE


def _csrf_token(html: bytes) -> str:
    match = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "start page did not render a csrf_token field"
    return match.group(1).decode()


def test_account_routes_are_gone(client):
    for path in ("/login", "/register", "/verify-email", "/forgot-password", "/dashboard", "/onboarding", "/settings"):
        assert client.get(path).status_code == 404


def test_start_page_renders_wizard(client):
    response = client.get("/start")
    assert response.status_code == 200
    assert b'class="auth-shell"' in response.data
    assert b"data-onboarding" in response.data
    assert b'value="gu"' in response.data
    assert b"Gujarati" in response.data
    assert len(re.findall(rb"data-step-panel(?:>|\\s)", response.data)) == 5


def test_start_call_persists_profile_and_needs_no_login(client, app):
    response = client.post("/calls", data=PROFILE)
    assert response.status_code == 302
    location = response.headers["Location"]
    assert "/calls/" in location
    assert "invite_token=" in location

    with app.app_context():
        call = db.session.query(Call).one()
        host = db.session.get(CallParticipant, call.host_participant_id)
        assert host.display_name == "Host User"
        assert host.preferred_language.value == "en"

    waiting = client.get(urlparse(location).path + "?" + urlparse(location).query)
    assert waiting.status_code == 200
    assert b"Waiting for the other person" in waiting.data


def test_start_rejects_unknown_language(client, app):
    response = client.post("/calls", data={**PROFILE, "preferred_language": "fr"})
    assert response.status_code == 200
    with app.app_context():
        assert db.session.query(Call).count() == 0


def test_csrf_time_limit_is_seconds_not_timedelta():
    assert isinstance(Config.WTF_CSRF_TIME_LIMIT, int)
    assert not isinstance(Config.WTF_CSRF_TIME_LIMIT, bool)
    assert Config.WTF_CSRF_TIME_LIMIT > 0


def test_csrf_token_validates_under_real_config(csrf_app):
    with csrf_app.test_request_context():
        validate_csrf(generate_csrf())


def test_start_succeeds_with_csrf_token(csrf_client, csrf_app):
    form = csrf_client.get("/start")
    assert form.status_code == 200
    token = _csrf_token(form.data)

    response = csrf_client.post("/start", data={**PROFILE, "csrf_token": token})
    assert response.status_code == 302
    assert "/calls/" in response.headers["Location"]

    with csrf_app.app_context():
        assert db.session.query(Call).count() == 1


def test_start_rejects_missing_and_bad_csrf_token(csrf_client, csrf_app):
    missing = csrf_client.post("/start", data=PROFILE)
    assert missing.status_code == 400

    bad = csrf_client.post("/start", data={**PROFILE, "csrf_token": "not-a-token"})
    assert bad.status_code == 400

    with csrf_app.app_context():
        assert db.session.query(Call).count() == 0
