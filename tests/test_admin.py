from __future__ import annotations

from sqlalchemy import select

from app.extensions import db
from app.models import Call
from tests.helpers import create_call


ADMIN = {"email": "admin@suno.test", "password": "admin-test-password"}


def _admin_login(client, email=ADMIN["email"], password=ADMIN["password"]):
    return client.post("/admin/login", data={"email": email, "password": password})


def test_admin_home_requires_admin_session(client):
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]

    blocked = client.get("/admin/")
    assert blocked.status_code == 302
    assert "/admin/login" in blocked.headers["Location"]


def test_admin_login_rejects_wrong_password_and_accepts_env_credentials(client):
    wrong = _admin_login(client, password="not-the-admin-password")
    assert wrong.status_code == 200
    assert b"not correct" in wrong.data

    ok = _admin_login(client)
    assert ok.status_code == 302
    assert ok.headers["Location"].endswith("/admin/")
    assert client.get("/admin/").status_code == 200


def test_admin_lists_calls_not_accounts(app):
    host = app.test_client()
    create_call(host, display_name="Host User")

    admin = app.test_client()
    _admin_login(admin)
    overview = admin.get("/admin/")
    assert overview.status_code == 200
    assert b"Users" not in overview.data or b"Participants" in overview.data
    assert admin.get("/admin/users").status_code == 404

    calls_page = admin.get("/admin/calls")
    assert calls_page.status_code == 200
    assert b"Host User" in calls_page.data

    with app.app_context():
        call = db.session.scalars(select(Call)).first()
        assert call is not None
        call_id = call.id

    call_page = admin.get(f"/admin/calls/{call_id}")
    assert call_page.status_code == 200
    assert b"Host User" in call_page.data
    assert b"Waiting" in call_page.data or b"Not joined" in call_page.data
