from __future__ import annotations

from datetime import timezone

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user
from sqlalchemy import func, or_, select

from app.blueprints.guards import onboarding_required, verified_required
from app.extensions import db
from app.forms import OnboardingForm, ProfileForm
from app.models import Call, Transcript
from app.models.enums import (
    CallStatus,
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    PreferredLanguage,
    SpeakingAbility,
)

bp = Blueprint("profile", __name__)


def _profile_context(**extra):
    context = {"user": current_user, "active_nav": None}
    context.update(extra)
    return context


def _apply_profile(user, form) -> None:
    user.hearing_status = HearingStatus(form.hearing_status.data)
    user.speaking_ability = SpeakingAbility(form.speaking_ability.data)
    user.preferred_language = PreferredLanguage(form.preferred_language.data)
    user.caption_font_size = CaptionFontSize(form.caption_font_size.data)
    user.caption_position = CaptionPosition(form.caption_position.data)


def _seed_form(form, user) -> None:
    if request.method != "GET":
        return
    fields = (
        "hearing_status",
        "speaking_ability",
        "preferred_language",
        "caption_font_size",
        "caption_position",
    )
    for field_name in fields:
        value = getattr(user, field_name)
        if value is not None:
            getattr(form, field_name).data = value.value


@bp.route("/onboarding", methods=["GET", "POST"])
@verified_required
def onboarding():
    if current_user.onboarding_completed and request.method == "GET":
        return redirect(url_for("profile.dashboard"))

    form = OnboardingForm()
    _seed_form(form, current_user)
    if form.validate_on_submit():
        _apply_profile(current_user, form)
        current_user.onboarding_completed = True
        db.session.commit()
        flash("Your call profile is ready.", "success")
        return redirect(url_for("profile.dashboard"))

    return render_template(
        "pages/onboarding.html", **_profile_context(form=form)
    )


def _call_view(call: Call, user_id) -> dict:
    other = call.other_participant(user_id)
    started = call.started_at or call.created_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    duration = call.duration_seconds or 0
    language_pair = "—"
    if other and current_user.preferred_language and other.preferred_language:
        language_pair = (
            f"{current_user.preferred_language.value.upper()} to "
            f"{other.preferred_language.value.upper()}"
        )
    return {
        "id": str(call.id),
        "other_name": other.name if other else "Waiting for guest",
        "other_initials": other.initials if other else "—",
        "date": started.strftime("%d %b %Y"),
        "time": started.strftime("%H:%M"),
        "duration": f"{duration // 60} min {duration % 60:02d} sec",
        "status": call.status.value,
        "language_pair": language_pair,
        "profile_note": (
            other.hearing_status.value.replace("_", " ").title()
            if other and other.hearing_status
            else "Not joined"
        ),
        "transcript_id": (
            str(call.transcript.id) if call.transcript is not None else None
        ),
    }


@bp.get("/dashboard")
@onboarding_required
def dashboard():
    calls = list(
        db.session.scalars(
            select(Call)
            .where(
                or_(
                    Call.host_user_id == current_user.id,
                    Call.guest_user_id == current_user.id,
                ),
                Call.status.in_([CallStatus.ENDED, CallStatus.CANCELLED]),
            )
            .order_by(Call.created_at.desc())
            .limit(25)
        )
    )
    call_views = [_call_view(call, current_user.id) for call in calls]
    completed = [call for call in calls if call.status == CallStatus.ENDED]
    minutes = sum(call.duration_seconds or 0 for call in completed) // 60
    transcript_count = db.session.scalar(
        select(func.count(Transcript.id))
        .join(Call, Transcript.call_id == Call.id)
        .where(
            or_(
                Call.host_user_id == current_user.id,
                Call.guest_user_id == current_user.id,
            )
        )
    )
    stats = [
        {
            "figure": str(len(completed)),
            "label": "Completed calls",
            "detail": "Your private history",
        },
        {
            "figure": f"{minutes} min",
            "label": "Time on calls",
            "detail": "Across completed calls",
        },
        {
            "figure": str(transcript_count or 0),
            "label": "Transcripts saved",
            "detail": "Only you and the other participant",
        },
    ]
    return render_template(
        "pages/dashboard.html",
        **_profile_context(
            active_nav="dashboard",
            calls=call_views,
            stats=stats,
            empty=not call_views,
        ),
    )


@bp.route("/settings", methods=["GET", "POST"])
@onboarding_required
def settings():
    form = ProfileForm()
    _seed_form(form, current_user)
    if form.validate_on_submit():
        if form.new_password.data and not current_user.check_password(
            form.current_password.data
        ):
            form.current_password.errors.append("Current password is incorrect.")
        else:
            _apply_profile(current_user, form)
            if form.new_password.data:
                current_user.set_password(form.new_password.data)
                current_user.reset_version += 1
                session["auth_version"] = current_user.reset_version
            db.session.commit()
            flash("Preferences saved.", "success")
            return redirect(url_for("profile.settings"))

    return render_template(
        "pages/settings.html",
        **_profile_context(active_nav="settings", form=form),
    )
