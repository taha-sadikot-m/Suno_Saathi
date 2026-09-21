import json
from types import SimpleNamespace

import jwt

from app.services.google_cloud import (
    GoogleTextToSpeechProvider,
    GoogleTranslationProvider,
)
from app.services.livekit import LiveKitService
from app.services.mail import ResendMailProvider
from app.services.providers import (
    FakeMailProvider,
    FakeTextToSpeechProvider,
    FakeTranslationProvider,
)


def test_fake_provider_contracts():
    mail = FakeMailProvider()
    message_id = mail.send(
        to="test@example.com",
        subject="Test",
        html="<p>Test</p>",
        text="Test",
    )
    assert message_id == "fake-email-1"
    assert mail.outbox[0]["to"] == "test@example.com"

    translator = FakeTranslationProvider()
    assert translator.translate("hello", "en", "en") == "hello"
    assert translator.translate("hello", "en", "gu") == "[gu] hello"

    audio = FakeTextToSpeechProvider().synthesize("hello", "en")
    assert audio.mime_type == "audio/pcm"
    assert audio.sample_rate == 24000
    assert audio.content == b"en:hello"


def test_livekit_token_is_short_lived_and_room_scoped():
    service = LiveKitService(
        "test-key",
        "test-secret-that-is-at-least-32-characters",
        "ws://localhost:7880",
    )
    token = service.create_participant_token(
        room_name="room-123",
        identity="user-123",
        name="Test User",
        metadata={"call_id": "call-123", "preferred_language": "en"},
        ttl=__import__("datetime").timedelta(minutes=30),
    )
    claims = jwt.decode(
        token,
        "test-secret-that-is-at-least-32-characters",
        algorithms=["HS256"],
    )
    assert claims["iss"] == "test-key"
    assert claims["sub"] == "user-123"
    assert claims["video"]["room"] == "room-123"
    assert claims["video"]["roomJoin"] is True
    assert json.loads(claims["metadata"])["call_id"] == "call-123"
    assert claims["exp"] - claims["nbf"] <= 1801


def test_resend_provider_contract(monkeypatch):
    sent = []

    def fake_send(payload):
        sent.append(payload)
        return {"id": "email-123"}

    monkeypatch.setattr("resend.Emails.send", fake_send)
    provider = ResendMailProvider("re_test", "Suno <hello@example.com>")
    result = provider.send(
        to="person@example.com",
        subject="Verify",
        html="<p>Verify</p>",
        text="Verify",
        tags=[{"name": "category", "value": "verification"}],
    )
    assert result == "email-123"
    assert sent[0]["to"] == ["person@example.com"]
    assert sent[0]["tags"][0]["value"] == "verification"


def test_google_translation_contract():
    requests = []
    provider = GoogleTranslationProvider.__new__(GoogleTranslationProvider)
    provider.project_id = "project-123"

    class Client:
        def translate_text(self, *, request):
            requests.append(request)
            return SimpleNamespace(
                translations=[SimpleNamespace(translated_text="नमस्ते")]
            )

    provider.client = Client()
    assert provider.translate("hello", "en", "en") == "hello"
    assert provider.translate("hello", "en", "hi") == "नमस्ते"
    assert requests[0]["parent"] == "projects/project-123/locations/global"
    assert requests[0]["source_language_code"] == "en"
    assert requests[0]["target_language_code"] == "hi"


def test_google_tts_contract():
    requests = []
    provider = GoogleTextToSpeechProvider.__new__(GoogleTextToSpeechProvider)

    class Client:
        def synthesize_speech(self, *, request):
            requests.append(request)
            return SimpleNamespace(audio_content=b"RIFF-test-wave")

    provider.client = Client()
    audio = provider.synthesize("hello", "en")
    assert audio.content == b"RIFF-test-wave"
    assert audio.sample_rate == 24000
    assert requests[0]["voice"].language_code == "en-US"
    assert requests[0]["audio_config"].sample_rate_hertz == 24000
    gu = provider.synthesize("kem cho", "gu")
    assert requests[1]["voice"].language_code == "gu-IN"
