from __future__ import annotations

import pytest

from app import create_app
from app.config import TestingConfig
from app.extensions import db


class CsrfTestingConfig(TestingConfig):
    """Testing config that keeps CSRF on so the token path is exercised."""

    WTF_CSRF_ENABLED = True


@pytest.fixture()
def app():
    app = create_app(TestingConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def csrf_app():
    app = create_app(CsrfTestingConfig)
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
