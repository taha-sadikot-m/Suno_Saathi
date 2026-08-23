from __future__ import annotations

from datetime import timezone
from urllib.parse import urljoin, urlparse

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_user, logout_user
from sqlalchemy import select

from app.extensions import db, limiter
from app.forms import (
    EmailOnlyForm,
    LoginForm,
    RegisterForm,
    ResendVerificationForm,
    ResetPasswordForm,
)
from app.models import EmailToken, User
from app.models.enums import EmailTokenPurpose
from app.models.user import utcnow
from app.services.mail import send_password_reset_email, send_verification_email
from app.services.tokens import consume_email_token, hash_token, issue_email_token

bp = Blueprint("auth", __name__)


def _safe_next(value: str | None) -> str | None:
    if not value:
        return None
    base = urlparse(request.host_url)
    target = urlparse(urljoin(request.host_url, value))
    if target.scheme in {"http", "https"} and target.netloc == base.netloc:
        return target.path + (f"?{target.query}" if target.query else "")
    return None


def _send_verification(user: User) -> None:
    raw, _token = issue_email_token(
        user,
        EmailTokenPurpose.VERIFY_EMAIL,
        current_app.config["VERIFY_TOKEN_TTL"],
        requested_ip=request.remote_addr,
    )
    verify_url = url_for("auth.verify_email_token", token=raw, _external=True)
    send_verification_email(user.email, user.name, verify_url)


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("profile.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        email = User.normalize_email(form.email.data)
        existing = db.session.scalar(select(User).where(User.email == email))
        if existing:
            form.email.errors.append(
                "An account with this email already exists. Log in instead."
            )
        else:
            user = User(email=email, name=form.name.data.strip())
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()
            _send_verification(user)
            db.session.commit()
            session["pending_verification_email"] = user.email
            flash("We sent you a verification link.", "success")
            return redirect(url_for("auth.verify_email"))

    return render_template("pages/register.html", form=form)


@bp.route("/verify-email", methods=["GET", "POST"])
@limiter.limit("4 per hour", methods=["POST"])
def verify_email():
    form = ResendVerificationForm()
    email = session.get("pending_verification_email")

    if form.validate_on_submit():
        user = (
            db.session.scalar(select(User).where(User.email == email))
            if email
            else None
        )
        if user and not user.is_verified:
            latest = db.session.scalar(
                select(EmailToken)
                .where(
                    EmailToken.user_id == user.id,
                    EmailToken.purpose == EmailTokenPurpose.VERIFY_EMAIL,
                )
                .order_by(EmailToken.created_at.desc())
                .limit(1)
            )
            now = utcnow()
            if latest:
                created = latest.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if now - created < current_app.config["EMAIL_RESEND_COOLDOWN"]:
                    flash(
                        "Please wait a minute before requesting another email.",
                        "info",
                    )
                    return redirect(url_for("auth.verify_email"))
            _send_verification(user)
            db.session.commit()
        flash(
            "If that address still needs verification, a new email is on its way.",
            "success",
        )
        return redirect(url_for("auth.verify_email"))

    return render_template("pages/verify_email.html", form=form, email=email)


@bp.get("/verify-email/<token>")
@limiter.limit("20 per hour")
def verify_email_token(token: str):
    email_token = consume_email_token(token, EmailTokenPurpose.VERIFY_EMAIL)
    if not email_token:
        flash("That verification link is invalid or has expired.", "error")
        return redirect(url_for("auth.verify_email"))

    user = email_token.user
    user.email_verified_at = user.email_verified_at or utcnow()
    db.session.commit()
    login_user(user)
    session["auth_version"] = user.reset_version
    session.pop("pending_verification_email", None)
    flash("Your email is verified. Now set up your call profile.", "success")
    return redirect(url_for("profile.onboarding"))


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per 15 minutes", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("profile.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        email = User.normalize_email(form.email.data)
        user = db.session.scalar(select(User).where(User.email == email))
        if not user or not user.check_password(form.password.data) or user.is_disabled:
            form.password.errors.append("Email or password is not correct.")
        elif not user.is_verified:
            session["pending_verification_email"] = user.email
            flash("Verify your email before logging in.", "info")
            return redirect(url_for("auth.verify_email"))
        else:
            login_user(user, remember=form.remember.data)
            session["auth_version"] = user.reset_version
            destination = _safe_next(request.args.get("next"))
            if destination:
                return redirect(destination)
            if not user.onboarding_completed:
                return redirect(url_for("profile.onboarding"))
            return redirect(url_for("profile.dashboard"))

    return render_template("pages/login.html", form=form)


@bp.post("/logout")
def logout():
    logout_user()
    session.pop("auth_version", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("pages.landing"))


@bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def forgot_password():
    form = EmailOnlyForm()
    if form.validate_on_submit():
        email = User.normalize_email(form.email.data)
        user = db.session.scalar(select(User).where(User.email == email))
        if user and user.is_verified:
            raw, _token = issue_email_token(
                user,
                EmailTokenPurpose.RESET_PASSWORD,
                current_app.config["RESET_TOKEN_TTL"],
                requested_ip=request.remote_addr,
            )
            reset_url = url_for("auth.reset_password", token=raw, _external=True)
            send_password_reset_email(user.email, user.name, reset_url)
            db.session.commit()
        flash(
            "If an account exists for that email, a reset link is on its way.",
            "success",
        )
        return redirect(url_for("auth.forgot_password"))
    return render_template("pages/forgot_password.html", form=form)


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("10 per hour")
def reset_password(token: str):
    token_record = db.session.scalar(
        select(EmailToken).where(
            EmailToken.token_hash == hash_token(token),
            EmailToken.purpose == EmailTokenPurpose.RESET_PASSWORD,
        )
    )
    if not token_record or not token_record.is_valid:
        flash("That reset link is invalid or has expired.", "error")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        consumed = consume_email_token(token, EmailTokenPurpose.RESET_PASSWORD)
        if not consumed:
            flash("That reset link is invalid or has expired.", "error")
            return redirect(url_for("auth.forgot_password"))
        user = consumed.user
        user.set_password(form.password.data)
        user.reset_version += 1
        db.session.commit()
        logout_user()
        session.pop("auth_version", None)
        flash("Your password has been reset. Log in with the new password.", "success")
        return redirect(url_for("auth.login"))
    return render_template("pages/reset_password.html", form=form)
