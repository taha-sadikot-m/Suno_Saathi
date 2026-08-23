"""Resend-backed transactional email service."""

from __future__ import annotations

import resend
from flask import current_app, render_template

from app.services.providers import FakeMailProvider, MailProvider


class ResendMailProvider:
    def __init__(self, api_key: str, from_email: str) -> None:
        self.api_key = api_key
        self.from_email = from_email

    def send(
        self,
        *,
        to: str,
        subject: str,
        html: str,
        text: str,
        tags: list[dict[str, str]] | None = None,
    ) -> str | None:
        resend.api_key = self.api_key
        payload = {
            "from": self.from_email,
            "to": [to],
            "subject": subject,
            "html": html,
            "text": text,
        }
        if tags:
            payload["tags"] = tags
        result = resend.Emails.send(payload)
        if isinstance(result, dict):
            return result.get("id")
        return getattr(result, "id", None)


def get_mail_provider() -> MailProvider:
    provider = current_app.extensions.get("mail_provider")
    if provider is not None:
        return provider
    if current_app.config["MAIL_SUPPRESS_SEND"]:
        provider = FakeMailProvider()
    else:
        api_key = current_app.config["RESEND_API_KEY"]
        if not api_key:
            raise RuntimeError("RESEND_API_KEY is required to send email")
        provider = ResendMailProvider(
            api_key, current_app.config["RESEND_FROM_EMAIL"]
        )
    current_app.extensions["mail_provider"] = provider
    return provider


def send_verification_email(to: str, name: str, verify_url: str) -> str | None:
    return get_mail_provider().send(
        to=to,
        subject="Verify your Suno Saathi email",
        html=render_template(
            "email/verify_email.html", name=name, action_url=verify_url
        ),
        text=render_template(
            "email/verify_email.txt", name=name, action_url=verify_url
        ),
        tags=[{"name": "category", "value": "email-verification"}],
    )


def send_password_reset_email(to: str, name: str, reset_url: str) -> str | None:
    return get_mail_provider().send(
        to=to,
        subject="Reset your Suno Saathi password",
        html=render_template(
            "email/reset_password.html", name=name, action_url=reset_url
        ),
        text=render_template(
            "email/reset_password.txt", name=name, action_url=reset_url
        ),
        tags=[{"name": "category", "value": "password-reset"}],
    )
