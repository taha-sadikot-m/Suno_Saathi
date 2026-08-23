from __future__ import annotations

from sqlalchemy import select

from app.extensions import db
from app.models import Call, User
ADMIN = {"email": "admin@suno.test", "password": "admin-test-password"}


def _admin_login(client, email=ADMIN["email"], password=ADMIN["password"]):
    return client.post("/admin/login", data={"email": email, "password": password})


def test_admin_home_requires_admin_session(client, user_factory, login):
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]

    user_factory()
    login()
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


def test_admin_lists_other_users_and_calls(client, user_factory, login, app):
    host = user_factory(email="host@example.com", name="Host User")
    guest = user_factory(email="guest@example.com", name="Guest User")
    login("host@example.com")
    created = client.post("/calls")
    assert created.status_code == 302
    client.post("/logout")

    _admin_login(client)
    users_page = client.get("/admin/users")
    assert users_page.status_code == 200
    assert b"host@example.com" in users_page.data
    assert b"guest@example.com" in users_page.data

    calls_page = client.get("/admin/calls")
    assert calls_page.status_code == 200
    assert b"Host User" in calls_page.data

    with app.app_context():
        call = db.session.scalars(select(Call)).first()
        assert call is not None
        call_id = call.id
        host_id = host.id
        guest_id = guest.id

    user_page = client.get(f"/admin/users/{host_id}")
    assert user_page.status_code == 200
    assert b"host@example.com" in user_page.data

    call_page = client.get(f"/admin/calls/{call_id}")
    assert call_page.status_code == 200
    assert b"Host User" in call_page.data
    assert b"Waiting" in call_page.data or b"Not joined" in call_page.data
    assert guest_id  # guest exists even if they have not joined yet


def test_admin_disable_blocks_login_and_enable_restores_it(
    client, user_factory, login, app
):
    user = user_factory(email="member@example.com")
    _admin_login(client)
    disable = client.post(f"/admin/users/{user.id}/disable")
    assert disable.status_code == 302

    with app.app_context():
        stored = db.session.get(User, user.id)
        assert stored.disabled_at is not None

    client.post("/admin/logout")
    denied = login("member@example.com")
    assert denied.status_code == 200
    assert client.get("/dashboard").status_code == 302

    _admin_login(client)
    enable = client.post(f"/admin/users/{user.id}/enable")
    assert enable.status_code == 302
    client.post("/admin/logout")

    allowed = login("member@example.com")
    assert allowed.status_code == 302
    assert client.get("/dashboard").status_code == 200


def test_admin_force_verify_sets_email_verified_at(client, user_factory, app):
    user = user_factory(email="pending@example.com", verified=False, onboarded=False)
    _admin_login(client)
    response = client.post(f"/admin/users/{user.id}/verify")
    assert response.status_code == 302
    with app.app_context():
        stored = db.session.get(User, user.id)
        assert stored.email_verified_at is not None
