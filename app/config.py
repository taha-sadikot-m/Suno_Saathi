"""Environment-backed application configuration."""

from __future__ import annotations

import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _database_uri() -> str:
    """Pin PostgreSQL URLs to psycopg3, the only driver we ship."""
    raw = os.getenv("DATABASE_URL", "sqlite:///suno_saathi_dev.db").strip()
    for prefix in ("postgres://", "postgresql://"):
        if raw.startswith(prefix):
            return "postgresql+psycopg://" + raw[len(prefix) :]
    return raw


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Serverless Postgres (Neon) drops idle connections when the compute
    # suspends, so verify a connection before use and retire it well before
    # the pooler's own idle cutoff.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
    RESEND_FROM_EMAIL = os.getenv(
        "RESEND_FROM_EMAIL", "Suno Saathi <onboarding@resend.dev>"
    )

    LIVEKIT_URL = os.getenv("LIVEKIT_URL", "ws://127.0.0.1:7880")
    LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
    LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")
    LIVEKIT_WEBHOOK_API_KEY = os.getenv(
        "LIVEKIT_WEBHOOK_API_KEY", LIVEKIT_API_KEY
    )
    LIVEKIT_WEBHOOK_API_SECRET = os.getenv(
        "LIVEKIT_WEBHOOK_API_SECRET", LIVEKIT_API_SECRET
    )

    DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "")
    GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    INTERNAL_AGENT_SECRET = os.getenv("INTERNAL_AGENT_SECRET", "")
    INTERNAL_API_BASE_URL = os.getenv(
        "INTERNAL_API_BASE_URL", APP_BASE_URL
    ).rstrip("/")

    VERIFY_TOKEN_TTL = timedelta(hours=24)
    RESET_TOKEN_TTL = timedelta(hours=1)
    INVITE_TOKEN_TTL = timedelta(hours=24)
    LIVEKIT_TOKEN_TTL = timedelta(minutes=30)
    EMAIL_RESEND_COOLDOWN = timedelta(seconds=60)

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    # Flask-WTF forwards this to itsdangerous as `max_age`, which requires
    # a plain integer of seconds; a timedelta raises TypeError on validation.
    WTF_CSRF_TIME_LIMIT = int(timedelta(hours=2).total_seconds())

    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    MAIL_SUPPRESS_SEND = _bool("MAIL_SUPPRESS_SEND", False)
    PROVIDER_FAKE_MODE = _bool("PROVIDER_FAKE_MODE", False)

    ADMIN_EMAIL = (os.getenv("ADMIN_EMAIL") or "").strip()
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD") or ""


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    MAIL_SUPPRESS_SEND = True
    PROVIDER_FAKE_MODE = True
    INTERNAL_AGENT_SECRET = "test-agent-secret"
    LIVEKIT_API_KEY = "test-key"
    LIVEKIT_API_SECRET = "test-secret-that-is-at-least-32-characters"
    LIVEKIT_WEBHOOK_API_KEY = LIVEKIT_API_KEY
    LIVEKIT_WEBHOOK_API_SECRET = LIVEKIT_API_SECRET
    SERVER_NAME = "localhost"
    ADMIN_EMAIL = "admin@suno.test"
    ADMIN_PASSWORD = "admin-test-password"


class ProductionConfig(Config):
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True

    @classmethod
    def validate(cls) -> None:
        required_names = (
            "SECRET_KEY",
            "DATABASE_URL",
            "APP_BASE_URL",
            "RESEND_API_KEY",
            "RESEND_FROM_EMAIL",
            "LIVEKIT_API_KEY",
            "LIVEKIT_API_SECRET",
            "DEEPGRAM_API_KEY",
            "GOOGLE_CLOUD_PROJECT",
            "GOOGLE_APPLICATION_CREDENTIALS",
            "INTERNAL_AGENT_SECRET",
            "ADMIN_EMAIL",
            "ADMIN_PASSWORD",
        )
        missing = [name for name in required_names if not os.getenv(name)]
        if missing:
            raise RuntimeError(
                "Missing required production configuration: "
                + ", ".join(sorted(set(missing)))
            )


CONFIG_BY_NAME = {
    "development": Config,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
