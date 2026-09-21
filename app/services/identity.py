"""Browser-session identity for anonymous call participants."""

from __future__ import annotations

import uuid

from flask import session

SESSION_KEY = "call_participants"


def remember_participant(call_id: uuid.UUID, participant_id: uuid.UUID) -> None:
    mapping = dict(session.get(SESSION_KEY) or {})
    mapping[str(call_id)] = str(participant_id)
    session[SESSION_KEY] = mapping


def participant_id_for(call_id: uuid.UUID) -> uuid.UUID | None:
    raw = (session.get(SESSION_KEY) or {}).get(str(call_id))
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except (TypeError, ValueError):
        return None


def session_participant_ids() -> list[uuid.UUID]:
    values = (session.get(SESSION_KEY) or {}).values()
    ids: list[uuid.UUID] = []
    for raw in values:
        try:
            ids.append(uuid.UUID(raw))
        except (TypeError, ValueError):
            continue
    return ids
