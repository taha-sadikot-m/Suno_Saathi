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
from sqlalchemy import select

from app.extensions import csrf, db, limiter
from app.forms import ActionForm, CallProfileForm
from app.models import Call, CallParticipant, Transcript
from app.models.enums import (
    LANGUAGE_LABELS,
    CallStatus,
    CaptionFontSize,
    CaptionPosition,
    HearingStatus,
    ParticipantRole,
    PreferredLanguage,
    SpeakingAbility,
)
from app.models.clock import utcnow
from app.services.identity import participant_id_for, remember_participant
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


def _current_participant(call: Call) -> CallParticipant | None:
    participant_id = participant_id_for(call.id)
    if participant_id is None or not call.is_participant(participant_id):
        return None
    return db.session.get(CallParticipant, participant_id)


def _require_participant(call: Call) -> CallParticipant:
    participant = _current_participant(call)
    if participant is None:
        abort(403)
    return participant


def _profile_key(person: CallParticipant) -> str:
    if person.speaking_ability == SpeakingAbility.CANNOT_SPEAK:
        return "nonspeaking"
    if person.hearing_status == HearingStatus.DEAF:
        return "deaf"
    if person.hearing_status == HearingStatus.HARD_OF_HEARING:
        return "hoh"
    return "hearing"


def _apply_profile(form: CallProfileForm, participant: CallParticipant) -> None:
    participant.display_name = form.display_name.data.strip()
    participant.hearing_status = HearingStatus(form.hearing_status.data)
    participant.speaking_ability = SpeakingAbility(form.speaking_ability.data)
    participant.preferred_language = PreferredLanguage(form.preferred_language.data)
    participant.caption_font_size = CaptionFontSize(form.caption_font_size.data)
    participant.caption_position = CaptionPosition(form.caption_position.data)


def _participant_from_form(call: Call, role: ParticipantRole, form: CallProfileForm) -> CallParticipant:
    participant = CallParticipant(call=call, role=role)
    _apply_profile(form, participant)
    db.session.add(participant)
    return participant


def _person_entry(person: CallParticipant, *, is_self: bool) -> dict:
    return {
        "id": str(person.id),
        "name": person.name,
        "is_self": is_self,
        "initials": person.initials,
        "language": LANGUAGE_LABELS[person.preferred_language],
    }


def _call_context(domain_call: Call, person: CallParticipant, **extra) -> dict:
    profile = _profile_key(person)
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
    other = domain_call.other_participant(person.id)
    other_entry = _person_entry(other, is_self=False) if other else None
    participants = [_person_entry(person, is_self=True)]
    if other_entry:
        participants.append(other_entry)
    context = {
        "user": person,
        "active_nav": None,
        "call": domain_call,
        "profile": profile,
        "profile_label": profile_labels[profile],
        "profile_note": profile_notes[profile],
        "font": person.caption_font_size.value,
        "caption_size_class": CAPTION_SIZE_CLASSES[person.caption_font_size.value],
        "position": person.caption_position.value,
        "captions": [],
        "participants": participants,
        "other": other_entry,
        "language_pair": (
            f"{LANGUAGE_LABELS[person.preferred_language]} to "
            f"{LANGUAGE_LABELS[other.preferred_language]}"
            if other
            else None
        ),
        "show_composer": profile == "nonspeaking",
        "captions_prominent": profile in {"deaf", "hoh", "nonspeaking"},
        "show_volume": profile != "deaf",
    }
    context.update(extra)
    return context


@bp.route("/start", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def start():
    form = CallProfileForm()
    if form.validate_on_submit():
        raw_token, slug, token_hash = new_invite_token()
        call = Call(
            room_name=f"suno-{uuid.uuid4().hex}",
            invite_slug=slug,
            invite_token_hash=token_hash,
            invite_expires_at=utcnow() + current_app.config["INVITE_TOKEN_TTL"],
            status=CallStatus.WAITING,
        )
        call.transcript = Transcript()
        host = _participant_from_form(call, ParticipantRole.HOST, form)
        db.session.add(call)
        db.session.flush()
        call.host_participant_id = host.id
        db.session.commit()
        remember_participant(call.id, host.id)
        return redirect(
            url_for("calls.waiting", call_id=call.id, invite_token=raw_token)
        )
    return render_template(
        "pages/call_profile.html",
        form=form,
        mode="host",
        form_action=url_for("calls.start"),
    )


@bp.post("/calls")
@limiter.limit("10 per hour")
def create_call():
    return start()


@bp.route("/c/<token>", methods=["GET", "POST"])
@limiter.limit("30 per hour")
def invite(token: str):
    call = db.session.scalar(
        select(Call).where(Call.invite_token_hash == hash_token(token)).with_for_update()
    )
    if not call or call.invite_expired:
        flash("That call link is invalid or has expired.", "error")
        return redirect(url_for("pages.landing"))
    if call.status not in {CallStatus.WAITING, CallStatus.ACTIVE}:
        flash("That call has already ended.", "info")
        return redirect(url_for("pages.landing"))

    existing = _current_participant(call)
    if existing and existing.role == ParticipantRole.HOST:
        return redirect(url_for("calls.waiting", call_id=call.id))
    if existing and existing.role == ParticipantRole.GUEST:
        return redirect(url_for("calls.active", call_id=call.id))

    if call.guest_participant_id:
        abort(403)

    form = CallProfileForm()
    if form.validate_on_submit():
        guest = _participant_from_form(call, ParticipantRole.GUEST, form)
        db.session.flush()
        call.guest_participant_id = guest.id
        db.session.commit()
        remember_participant(call.id, guest.id)
        return redirect(url_for("calls.active", call_id=call.id))

    return render_template(
        "pages/call_profile.html",
        form=form,
        mode="guest",
        form_action=url_for("calls.invite", token=token),
        host_name=call.host.name if call.host else "Someone",
    )


@bp.get("/calls/<uuid:call_id>/waiting")
def waiting(call_id: uuid.UUID):
    call = _get_call(call_id)
    person = _require_participant(call)
    if call.status == CallStatus.ACTIVE:
        return redirect(url_for("calls.active", call_id=call.id))
    if call.status in {CallStatus.ENDED, CallStatus.CANCELLED}:
        return redirect(url_for("calls.ended", call_id=call.id))
    if person.role != ParticipantRole.HOST:
        return redirect(url_for("calls.active", call_id=call.id))
    raw_token = request.args.get("invite_token")
    invite_url = url_for("calls.invite", token=raw_token, _external=True) if raw_token else None
    return render_template(
        "pages/call_waiting.html",
        **_call_context(
            call,
            person,
            role="host",
            invite_url=invite_url,
            action_form=ActionForm(),
            call_state="waiting",
            call_state_label="Waiting to connect",
        ),
    )


@bp.get("/calls/<uuid:call_id>/active")
def active(call_id: uuid.UUID):
    call = _get_call(call_id)
    person = _require_participant(call)
    if not call.guest_participant_id:
        return redirect(url_for("calls.waiting", call_id=call.id))
    if call.status in {CallStatus.ENDED, CallStatus.CANCELLED}:
        return redirect(url_for("calls.ended", call_id=call.id))

    metadata = {
        "call_id": str(call.id),
        "user_id": str(person.id),
        "hearing_status": person.hearing_status.value,
        "speaking_ability": person.speaking_ability.value,
        "preferred_language": person.preferred_language.value,
        "caption_font_size": person.caption_font_size.value,
        "caption_position": person.caption_position.value,
    }
    token = get_livekit_service().create_participant_token(
        room_name=call.room_name,
        identity=str(person.id),
        name=person.name,
        metadata=metadata,
        ttl=current_app.config["LIVEKIT_TOKEN_TTL"],
    )
    return render_template(
        "pages/call_active.html",
        **_call_context(
            call,
            person,
            livekit_url=current_app.config["LIVEKIT_URL"],
            livekit_token=token,
            end_form=ActionForm(),
            call_state="active",
            call_state_label="Connecting",
        ),
    )


@bp.post("/calls/<uuid:call_id>/end")
def end(call_id: uuid.UUID):
    call = _get_call(call_id)
    _require_participant(call)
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
def cancel(call_id: uuid.UUID):
    call = _get_call(call_id)
    person = _require_participant(call)
    if person.role != ParticipantRole.HOST:
        abort(403)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    call.finish(cancelled=True)
    db.session.commit()
    return redirect(url_for("pages.landing"))


@bp.get("/calls/<uuid:call_id>/ended")
def ended(call_id: uuid.UUID):
    call = _get_call(call_id)
    person = _require_participant(call)
    other = call.other_participant(person.id)
    summary = {
        "id": str(call.id),
        "guest_name": other.name if other else "Guest",
        "guest_initials": other.initials if other else "—",
        "duration": f"{(call.duration_seconds or 0) // 60} min {(call.duration_seconds or 0) % 60:02d} sec",
        "started_at": call.started_at.strftime("%H:%M") if call.started_at else "—",
        "ended_at": call.ended_at.strftime("%H:%M") if call.ended_at else "—",
        "language_pair": (
            f"{person.preferred_language.value.upper()} to "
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
            person,
            call=summary,
            call_state="ended",
            call_state_label="Call ended",
        ),
    )


@bp.get("/api/calls/<uuid:call_id>/status")
def status(call_id: uuid.UUID):
    call = _get_call(call_id)
    _require_participant(call)
    return jsonify(
        {
            "id": str(call.id),
            "status": call.status.value,
            "guest_joined": call.guest_participant_id is not None,
            "active_url": (
                url_for("calls.active", call_id=call.id)
                if call.guest_participant_id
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

    if event.event == "participant_joined" and call.guest_participant_id:
        call.activate()
    elif event.event == "room_finished":
        call.finish()
        if call.transcript:
            call.transcript.finalized_at = call.transcript.finalized_at or utcnow()
        call.finalized_at = call.finalized_at or utcnow()
    db.session.commit()
    return "", 204
