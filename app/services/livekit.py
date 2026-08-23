from __future__ import annotations

import json
from datetime import timedelta

from flask import current_app
from livekit import api


class LiveKitService:
    def __init__(self, api_key: str, api_secret: str, url: str) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.url = url

    def create_participant_token(
        self,
        *,
        room_name: str,
        identity: str,
        name: str,
        metadata: dict,
        ttl: timedelta,
    ) -> str:
        grants = api.VideoGrants(
            room_join=True,
            room=room_name,
            can_publish=True,
            can_subscribe=True,
            can_publish_data=True,
        )
        return (
            api.AccessToken(self.api_key, self.api_secret)
            .with_identity(identity)
            .with_name(name)
            .with_metadata(json.dumps(metadata, separators=(",", ":")))
            .with_grants(grants)
            .with_ttl(ttl)
            .to_jwt()
        )

    async def delete_room(self, room_name: str) -> None:
        client = api.LiveKitAPI(self.url, self.api_key, self.api_secret)
        try:
            await client.room.delete_room(api.DeleteRoomRequest(room=room_name))
        finally:
            await client.aclose()


def get_livekit_service() -> LiveKitService:
    service = current_app.extensions.get("livekit_service")
    if service is not None:
        return service
    key = current_app.config["LIVEKIT_API_KEY"]
    secret = current_app.config["LIVEKIT_API_SECRET"]
    if not key or not secret:
        if not current_app.config["PROVIDER_FAKE_MODE"]:
            raise RuntimeError("LiveKit credentials are required")
        key, secret = "fake-key", "fake-secret-that-is-long-enough"
    service = LiveKitService(key, secret, current_app.config["LIVEKIT_URL"])
    current_app.extensions["livekit_service"] = service
    return service


def verify_webhook(body: str, authorization: str):
    key = current_app.config["LIVEKIT_WEBHOOK_API_KEY"]
    secret = current_app.config["LIVEKIT_WEBHOOK_API_SECRET"]
    receiver = api.WebhookReceiver(api.TokenVerifier(key, secret))
    token = authorization.removeprefix("Bearer ").strip()
    return receiver.receive(body, token)
