"""Opaque invite-token helpers."""

from __future__ import annotations

import hashlib
import secrets


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def new_invite_token() -> tuple[str, str, str]:
    raw = secrets.token_urlsafe(32)
    slug = secrets.token_urlsafe(9).replace("_", "").replace("-", "")[:12]
    return raw, slug, hash_token(raw)
