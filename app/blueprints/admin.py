from __future__ import annotations

import hashlib
import hmac
import math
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
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from app.blueprints.guards import ADMIN_SESSION_KEY, admin_required
from app.extensions import db, limiter
from app.forms import ActionForm, AdminLoginForm
from app.models import Call, CallParticipant, Transcript
from app.models.enums import CallStatus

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


_LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "gu": "Gujarati"}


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


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per 15 minutes", methods=["POST"])
def login():
    if session.get(ADMIN_SESSION_KEY):
        return redirect(url_for("admin.overview"))

    form = AdminLoginForm()
    if form.validate_on_submit():
        email = (form.email.data or "").strip().casefold()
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
    participant_count = db.session.scalar(select(func.count(CallParticipant.id))) or 0
    transcript_count = db.session.scalar(select(func.count(Transcript.id))) or 0
    call_counts = dict(
        db.session.execute(
            select(Call.status, func.count(Call.id)).group_by(Call.status)
        ).all()
    )
    recent_calls = db.session.scalars(
        select(Call)
        .options(joinedload(Call.host), joinedload(Call.guest))
        .order_by(Call.created_at.desc())
        .limit(6)
    ).unique().all()

    call_total = sum(call_counts.values()) if call_counts else 0
    stats = [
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
            "figure": str(participant_count),
            "label": "Participants",
            "detail": "Anonymous seats across every call",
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
            recent_calls=recent_calls,
        ),
    )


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
