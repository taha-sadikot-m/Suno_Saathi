"""Opaque, single-use token helpers."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from flask import current_app
from sqlalchemy import select, update

from app.extensions import db
from app.models import EmailToken, User
from app.models.enums import EmailTokenPurpose
from app.models.user import utcnow


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_ip(ip_address: str | None) -> str | None:
    if not ip_address:
        return None
    material = f"{current_app.config['SECRET_KEY']}:{ip_address}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def issue_email_token(
    user: User,
    purpose: EmailTokenPurpose,
    ttl: timedelta,
    *,
    requested_ip: str | None = None,
) -> tuple[str, EmailToken]:
    db.session.execute(
        update(EmailToken)
        .where(
            EmailToken.user_id == user.id,
            EmailToken.purpose == purpose,
            EmailToken.consumed_at.is_(None),
        )
        .values(consumed_at=utcnow())
    )
    raw_token = secrets.token_urlsafe(32)
    token = EmailToken(
        user=user,
        purpose=purpose,
        token_hash=hash_token(raw_token),
        expires_at=utcnow() + ttl,
        requested_ip_hash=hash_ip(requested_ip),
    )
    db.session.add(token)
    return raw_token, token


def consume_email_token(
    raw_token: str, purpose: EmailTokenPurpose
) -> EmailToken | None:
    token = db.session.scalar(
        select(EmailToken).where(
            EmailToken.token_hash == hash_token(raw_token),
            EmailToken.purpose == purpose,
        )
    )
    if not token or not token.is_valid:
        return None
    token.consumed_at = utcnow()
    return token


def new_invite_token() -> tuple[str, str, str]:
    raw = secrets.token_urlsafe(32)
    slug = secrets.token_urlsafe(9).replace("_", "").replace("-", "")[:12]
    return raw, slug, hash_token(raw)
