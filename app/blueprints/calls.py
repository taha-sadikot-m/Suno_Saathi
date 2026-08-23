from __future__ import annotations

import asyncio
import uuid

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import select

from app.blueprints.guards import onboarding_required
from app.extensions import csrf, db, limiter
from app.forms import ActionForm, JoinCallForm
from app.models import Call, Transcript
from app.models.enums import CallStatus, HearingStatus, SpeakingAbility
from app.models.user import utcnow
from app.services.livekit import get_livekit_service, verify_webhook
from app.services.tokens import hash_token, new_invite_token

bp = Blueprint("calls", __name__)

CAPTION_SIZE_CLASSES = {
    "small": "text-cap-small",
    "medium": "text-cap-medium",
    "large": "text-cap-large",
    "extra_large": "text-cap-xl",
}


def _get_call(call_id: uuid.UUID) -> Call:
    call = db.session.get(Call, call_id)
    if not call:
        abort(404)
    return call


def _participant_call(call_id: uuid.UUID) -> Call:
    call = _get_call(call_id)
    if not call.is_participant(current_user.id):
        abort(403)
    return call


def _profile_key(user) -> str:
    if user.speaking_ability == SpeakingAbility.CANNOT_SPEAK:
        return "nonspeaking"
    if user.hearing_status == HearingStatus.DEAF:
        return "deaf"
    if user.hearing_status == HearingStatus.HARD_OF_HEARING:
        return "hoh"
    return "hearing"


def _call_context(domain_call: Call, **extra) -> dict:
    profile = _profile_key(current_user)
    profile_labels = {
        "hearing": "Hearing",
        "hoh": "Hard of hearing",
        "deaf": "Deaf",
        "nonspeaking": "Cannot speak",
    }
    profile_notes = {
        "hearing": "Audio first, captions on demand",
        "hoh": "Captions plus volume control",
        "deaf": "Captions take the whole stage",
        "nonspeaking": "Captions plus type to speak",
    }
    other = domain_call.other_participant(current_user.id)
    participants = [
        {
            "name": "You",
            "initials": current_user.initials,
            "language": current_user.preferred_language.value.upper(),
            "presence": "connected",
            "speaking": False,
            "muted": False,
        }
    ]
    if other:
        participants.append(
            {
                "name": other.name,
                "initials": other.initials,
                "language": other.preferred_language.value.upper(),
                "presence": "connected",
                "speaking": False,
                "muted": False,
            }
        )
    context = {
        "user": current_user,
        "active_nav": None,
        "call": domain_call,
        "profile": profile,
        "profile_label": profile_labels[profile],
        "profile_note": profile_notes[profile],
        "font": current_user.caption_font_size.value,
        "caption_size_class": CAPTION_SIZE_CLASSES[
            current_user.caption_font_size.value
        ],
        "position": current_user.caption_position.value,
        "captions": [],
        "participants": participants,
        "show_composer": profile == "nonspeaking",
        "captions_prominent": profile in {"deaf", "hoh", "nonspeaking"},
        "show_volume": profile != "deaf",
    }
    context.update(extra)
    return context


@bp.post("/calls")
@onboarding_required
@limiter.limit("10 per hour")
def create_call():
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    raw_token, slug, token_hash = new_invite_token()
    call = Call(
        room_name=f"suno-{uuid.uuid4().hex}",
        invite_slug=slug,
        invite_token_hash=token_hash,
        invite_expires_at=utcnow() + current_app.config["INVITE_TOKEN_TTL"],
        host=current_user,
        status=CallStatus.WAITING,
    )
    call.transcript = Transcript()
    db.session.add(call)
    db.session.commit()
    return redirect(
        url_for("calls.waiting", call_id=call.id, invite_token=raw_token)
    )


@bp.route("/c/<token>", methods=["GET", "POST"])
@onboarding_required
@limiter.limit("30 per hour")
def invite(token: str):
    call = db.session.scalar(
        select(Call).where(Call.invite_token_hash == hash_token(token)).with_for_update()
    )
    if not call or call.invite_expired:
        flash("That call link is invalid or has expired.", "error")
        return redirect(url_for("profile.dashboard"))
    if call.status not in {CallStatus.WAITING, CallStatus.ACTIVE}:
        flash("That call has already ended.", "info")
        return redirect(url_for("profile.dashboard"))
    if call.host_user_id == current_user.id:
        return redirect(url_for("calls.waiting", call_id=call.id))
    if call.guest_user_id and call.guest_user_id != current_user.id:
        abort(403)

    form = JoinCallForm()
    if form.validate_on_submit():
        if call.guest_user_id is None:
            call.guest_user_id = current_user.id
            db.session.commit()
        return redirect(url_for("calls.active", call_id=call.id))

    return render_template(
        "pages/call_waiting.html",
        **_call_context(
            call,
            role="guest",
            join_form=form,
            call_state="waiting",
            call_state_label="Ready to join",
        ),
    )


@bp.get("/calls/<uuid:call_id>/waiting")
@onboarding_required
def waiting(call_id: uuid.UUID):
    call = _participant_call(call_id)
    if call.status == CallStatus.ACTIVE:
        return redirect(url_for("calls.active", call_id=call.id))
    if call.status in {CallStatus.ENDED, CallStatus.CANCELLED}:
        return redirect(url_for("calls.ended", call_id=call.id))
    if call.host_user_id != current_user.id:
        return redirect(url_for("calls.active", call_id=call.id))
    raw_token = request.args.get("invite_token")
    invite_url = url_for("calls.invite", token=raw_token, _external=True) if raw_token else None
    return render_template(
        "pages/call_waiting.html",
        **_call_context(
            call,
            role="host",
            invite_url=invite_url,
            action_form=ActionForm(),
            call_state="waiting",
            call_state_label="Waiting to connect",
        ),
    )


@bp.get("/calls/<uuid:call_id>/active")
@onboarding_required
def active(call_id: uuid.UUID):
    call = _participant_call(call_id)
    if not call.guest_user_id:
        return redirect(url_for("calls.waiting", call_id=call.id))
    if call.status in {CallStatus.ENDED, CallStatus.CANCELLED}:
        return redirect(url_for("calls.ended", call_id=call.id))

    metadata = {
        "call_id": str(call.id),
        "user_id": str(current_user.id),
        "hearing_status": current_user.hearing_status.value,
        "speaking_ability": current_user.speaking_ability.value,
        "preferred_language": current_user.preferred_language.value,
        "caption_font_size": current_user.caption_font_size.value,
        "caption_position": current_user.caption_position.value,
    }
    token = get_livekit_service().create_participant_token(
        room_name=call.room_name,
        identity=str(current_user.id),
        name=current_user.name,
        metadata=metadata,
        ttl=current_app.config["LIVEKIT_TOKEN_TTL"],
    )
    return render_template(
        "pages/call_active.html",
        **_call_context(
            call,
            livekit_url=current_app.config["LIVEKIT_URL"],
            livekit_token=token,
            end_form=ActionForm(),
            call_state="active",
            call_state_label="Connecting",
        ),
    )


@bp.post("/calls/<uuid:call_id>/end")
@onboarding_required
def end(call_id: uuid.UUID):
    call = _participant_call(call_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    call.finish()
    if call.transcript:
        call.transcript.finalized_at = utcnow()
    call.finalized_at = utcnow()
    db.session.commit()
    if not current_app.config["PROVIDER_FAKE_MODE"]:
        try:
            asyncio.run(get_livekit_service().delete_room(call.room_name))
        except Exception:
            current_app.logger.exception("Unable to close LiveKit room %s", call.room_name)
    return redirect(url_for("calls.ended", call_id=call.id))


@bp.post("/calls/<uuid:call_id>/cancel")
@onboarding_required
def cancel(call_id: uuid.UUID):
    call = _participant_call(call_id)
    if call.host_user_id != current_user.id:
        abort(403)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    call.finish(cancelled=True)
    db.session.commit()
    return redirect(url_for("profile.dashboard"))


@bp.get("/calls/<uuid:call_id>/ended")
@onboarding_required
def ended(call_id: uuid.UUID):
    call = _participant_call(call_id)
    other = call.other_participant(current_user.id)
    summary = {
        "id": str(call.id),
        "guest_name": other.name if other else "Guest",
        "guest_initials": other.initials if other else "—",
        "duration": f"{(call.duration_seconds or 0) // 60} min {(call.duration_seconds or 0) % 60:02d} sec",
        "started_at": call.started_at.strftime("%H:%M") if call.started_at else "—",
        "ended_at": call.ended_at.strftime("%H:%M") if call.ended_at else "—",
        "language_pair": (
            f"{current_user.preferred_language.value.upper()} to "
            f"{other.preferred_language.value.upper()}"
            if other
            else "—"
        ),
        "message_count": len(call.transcript.entries) if call.transcript else 0,
        "transcript_id": str(call.transcript.id) if call.transcript else None,
    }
    return render_template(
        "pages/call_ended.html",
        **_call_context(
            call,
            call=summary,
            call_state="ended",
            call_state_label="Call ended",
        ),
    )


@bp.get("/api/calls/<uuid:call_id>/status")
@onboarding_required
def status(call_id: uuid.UUID):
    call = _participant_call(call_id)
    return jsonify(
        {
            "id": str(call.id),
            "status": call.status.value,
            "guest_joined": call.guest_user_id is not None,
            "active_url": (
                url_for("calls.active", call_id=call.id)
                if call.guest_user_id
                else None
            ),
        }
    )


@bp.post("/webhooks/livekit")
@csrf.exempt
@limiter.exempt
def livekit_webhook():
    try:
        event = verify_webhook(
            request.get_data(as_text=True), request.headers.get("Authorization", "")
        )
    except Exception:
        current_app.logger.warning("Rejected invalid LiveKit webhook")
        abort(401)

    room_name = event.room.name if event.room else None
    call = (
        db.session.scalar(select(Call).where(Call.room_name == room_name))
        if room_name
        else None
    )
    if not call:
        return "", 204

    if event.event == "participant_joined" and call.guest_user_id:
        call.activate()
    elif event.event == "room_finished":
        call.finish()
        if call.transcript:
            call.transcript.finalized_at = call.transcript.finalized_at or utcnow()
        call.finalized_at = call.finalized_at or utcnow()
    db.session.commit()
    return "", 204
