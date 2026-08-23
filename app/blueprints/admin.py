from __future__ import annotations

import hashlib
import hmac
import math
import uuid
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
from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from app.blueprints.guards import ADMIN_SESSION_KEY, admin_required
from app.extensions import db, limiter
from app.forms import ActionForm, AdminLoginForm
from app.models import Call, Transcript, User
from app.models.enums import CallStatus
from app.models.user import utcnow

bp = Blueprint("admin", __name__, url_prefix="/admin")
PAGE_SIZE = 20


def _safe_next(value: str | None) -> str | None:
    if not value:
        return None
    base = urlparse(request.host_url)
    target = urlparse(urljoin(request.host_url, value))
    if (
        target.scheme in {"http", "https"}
        and target.netloc == base.netloc
        and target.path.startswith("/admin")
        and not target.path.startswith("/admin/login")
    ):
        return target.path + (f"?{target.query}" if target.query else "")
    return None


def _digest(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def _credentials_match(email: str, password: str) -> bool:
    expected_email = (current_app.config.get("ADMIN_EMAIL") or "").strip().casefold()
    expected_password = current_app.config.get("ADMIN_PASSWORD") or ""
    if not expected_email or not expected_password:
        hmac.compare_digest(_digest("missing"), _digest("missing"))
        return False
    email_ok = hmac.compare_digest(_digest(email), _digest(expected_email))
    password_ok = hmac.compare_digest(_digest(password), _digest(expected_password))
    return email_ok and password_ok


def _filters(**values) -> dict[str, str]:
    """Drop empty and default values so pagination links stay readable."""
    return {
        key: value
        for key, value in values.items()
        if value and value != "all"
    }


def _page() -> int:
    try:
        return max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        return 1


def _paginate(stmt, page: int):
    total = db.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    pages = max(1, math.ceil(total / PAGE_SIZE)) if total else 1
    page = min(page, pages)
    items = db.session.scalars(
        stmt.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    ).unique().all()
    return items, total, page, pages


def _duration_label(seconds: int | None) -> str:
    if not seconds:
        return "—"
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m {secs:02d}s"


# PreferredLanguage stores ISO codes, which read as "En" once title-cased.
_LANGUAGE_NAMES = {"en": "English", "hi": "Hindi"}


def _enum_label(value) -> str:
    if value is None:
        return "—"
    raw = str(value)
    return _LANGUAGE_NAMES.get(raw) or raw.replace("_", " ").title()


def _admin_context(**extra):
    context = {
        "action_form": ActionForm(),
        "admin_email": session.get("admin_email")
        or current_app.config.get("ADMIN_EMAIL")
        or "Admin",
        "active_nav": None,
        "duration_label": _duration_label,
        "enum_label": _enum_label,
    }
    context.update(extra)
    return context


def _load_user(user_id: uuid.UUID) -> User | None:
    user = db.session.get(User, user_id)
    if not user:
        flash("That user was not found.", "error")
    return user


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per 15 minutes", methods=["POST"])
def login():
    if session.get(ADMIN_SESSION_KEY):
        return redirect(url_for("admin.overview"))

    form = AdminLoginForm()
    if form.validate_on_submit():
        email = User.normalize_email(form.email.data)
        if _credentials_match(email, form.password.data or ""):
            session[ADMIN_SESSION_KEY] = True
            session["admin_email"] = email
            destination = _safe_next(request.args.get("next"))
            return redirect(destination or url_for("admin.overview"))
        form.password.errors.append("Email or password is not correct.")

    return render_template("pages/admin_login.html", form=form)


@bp.post("/logout")
@admin_required
def logout():
    session.pop(ADMIN_SESSION_KEY, None)
    session.pop("admin_email", None)
    flash("You have left the admin console.", "success")
    return redirect(url_for("admin.login"))


@bp.get("/")
@admin_required
def overview():
    user_total = db.session.scalar(select(func.count(User.id))) or 0
    user_verified = (
        db.session.scalar(
            select(func.count(User.id)).where(User.email_verified_at.is_not(None))
        )
        or 0
    )
    user_onboarded = (
        db.session.scalar(
            select(func.count(User.id)).where(User.onboarding_completed.is_(True))
        )
        or 0
    )
    user_disabled = (
        db.session.scalar(
            select(func.count(User.id)).where(User.disabled_at.is_not(None))
        )
        or 0
    )
    transcript_count = db.session.scalar(select(func.count(Transcript.id))) or 0
    call_counts = dict(
        db.session.execute(
            select(Call.status, func.count(Call.id)).group_by(Call.status)
        ).all()
    )
    recent_users = db.session.scalars(
        select(User).order_by(User.created_at.desc()).limit(6)
    ).all()
    recent_calls = db.session.scalars(
        select(Call)
        .options(joinedload(Call.host), joinedload(Call.guest))
        .order_by(Call.created_at.desc())
        .limit(6)
    ).unique().all()

    call_total = sum(call_counts.values()) if call_counts else 0
    stats = [
        {
            "figure": str(user_total),
            "label": "Users",
            "detail": f"{user_verified} verified",
        },
        {
            "figure": str(user_onboarded),
            "label": "Onboarded",
            "detail": (
                f"{user_total - user_onboarded} still to finish"
                if user_total > user_onboarded
                else "Everyone is set up"
            ),
        },
        {
            "figure": str(user_disabled),
            "label": "Disabled",
            "detail": "Blocked from signing in" if user_disabled else "No blocked accounts",
        },
        {
            "figure": str(call_total),
            "label": "Calls",
            "detail": " · ".join(
                f"{status.value} {call_counts.get(status, 0)}"
                for status in CallStatus
                if call_counts.get(status)
            )
            or "None yet",
        },
        {
            "figure": str(transcript_count),
            "label": "Transcripts",
            "detail": "Across every call",
        },
    ]
    return render_template(
        "pages/admin_overview.html",
        **_admin_context(
            active_nav="overview",
            stats=stats,
            recent_users=recent_users,
            recent_calls=recent_calls,
        ),
    )


@bp.get("/users")
@admin_required
def users():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status") or "all"
    stmt = select(User).order_by(User.created_at.desc())
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(User.email.ilike(pattern), User.name.ilike(pattern)))
    if status == "verified":
        stmt = stmt.where(User.email_verified_at.is_not(None))
    elif status == "unverified":
        stmt = stmt.where(User.email_verified_at.is_(None))
    elif status == "onboarded":
        stmt = stmt.where(User.onboarding_completed.is_(True))
    elif status == "disabled":
        stmt = stmt.where(User.disabled_at.is_not(None))

    items, total, page, pages = _paginate(stmt, _page())
    return render_template(
        "pages/admin_users.html",
        **_admin_context(
            active_nav="users",
            users=items,
            q=q,
            status=status,
            filters=_filters(q=q, status=status),
            total=total,
            page=page,
            pages=pages,
        ),
    )


@bp.get("/users/<uuid:user_id>")
@admin_required
def user_detail(user_id: uuid.UUID):
    user = _load_user(user_id)
    if not user:
        return redirect(url_for("admin.users"))

    calls = db.session.scalars(
        select(Call)
        .options(joinedload(Call.host), joinedload(Call.guest))
        .where(or_(Call.host_user_id == user.id, Call.guest_user_id == user.id))
        .order_by(Call.created_at.desc())
    ).unique().all()
    return render_template(
        "pages/admin_user_detail.html",
        **_admin_context(active_nav="users", account=user, calls=calls),
    )


@bp.post("/users/<uuid:user_id>/disable")
@admin_required
def disable_user(user_id: uuid.UUID):
    form = ActionForm()
    if not form.validate_on_submit():
        flash("That action could not be confirmed. Try again.", "error")
        return redirect(url_for("admin.user_detail", user_id=user_id))
    user = _load_user(user_id)
    if not user:
        return redirect(url_for("admin.users"))
    if not user.disabled_at:
        user.disabled_at = utcnow()
        user.reset_version += 1
        db.session.commit()
        flash(f"{user.email} is disabled and cannot log in.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.post("/users/<uuid:user_id>/enable")
@admin_required
def enable_user(user_id: uuid.UUID):
    form = ActionForm()
    if not form.validate_on_submit():
        flash("That action could not be confirmed. Try again.", "error")
        return redirect(url_for("admin.user_detail", user_id=user_id))
    user = _load_user(user_id)
    if not user:
        return redirect(url_for("admin.users"))
    user.disabled_at = None
    db.session.commit()
    flash(f"{user.email} can log in again.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.post("/users/<uuid:user_id>/verify")
@admin_required
def verify_user(user_id: uuid.UUID):
    form = ActionForm()
    if not form.validate_on_submit():
        flash("That action could not be confirmed. Try again.", "error")
        return redirect(url_for("admin.user_detail", user_id=user_id))
    user = _load_user(user_id)
    if not user:
        return redirect(url_for("admin.users"))
    if not user.email_verified_at:
        user.email_verified_at = utcnow()
        db.session.commit()
        flash(f"{user.email} is now marked as verified.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.get("/calls")
@admin_required
def calls():
    status_value = request.args.get("status") or "all"
    stmt = (
        select(Call)
        .options(joinedload(Call.host), joinedload(Call.guest))
        .order_by(Call.created_at.desc())
    )
    if status_value != "all":
        try:
            stmt = stmt.where(Call.status == CallStatus(status_value))
        except ValueError:
            status_value = "all"

    items, total, page, pages = _paginate(stmt, _page())
    return render_template(
        "pages/admin_calls.html",
        **_admin_context(
            active_nav="calls",
            calls=items,
            status=status_value,
            statuses=list(CallStatus),
            filters=_filters(status=status_value),
            total=total,
            page=page,
            pages=pages,
        ),
    )


@bp.get("/calls/<uuid:call_id>")
@admin_required
def call_detail(call_id: uuid.UUID):
    call = db.session.scalar(
        select(Call)
        .options(
            joinedload(Call.host),
            joinedload(Call.guest),
            selectinload(Call.transcript).selectinload(Transcript.entries),
        )
        .where(Call.id == call_id)
    )
    if not call:
        flash("That call was not found.", "error")
        return redirect(url_for("admin.calls"))

    entries = []
    if call.transcript:
        entries = sorted(call.transcript.entries, key=lambda item: item.sequence)
    return render_template(
        "pages/admin_call_detail.html",
        **_admin_context(active_nav="calls", call=call, entries=entries),
    )
