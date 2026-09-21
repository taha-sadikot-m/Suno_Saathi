from __future__ import annotations

from flask import current_app
from google.cloud import texttospeech, translate_v3

from app.services.providers import SynthesizedAudio


class GoogleTranslationProvider:
    def __init__(self, project_id: str) -> None:
        self.project_id = project_id
        self.client = translate_v3.TranslationServiceClient()

    def translate(self, text: str, source: str, target: str) -> str:
        if source == target:
            return text
        response = self.client.translate_text(
            request={
                "parent": f"projects/{self.project_id}/locations/global",
                "contents": [text],
                "mime_type": "text/plain",
                "source_language_code": source,
                "target_language_code": target,
            }
        )
        return response.translations[0].translated_text


class GoogleTextToSpeechProvider:
    VOICES = {
        "en": ("en-US", "en-US-Neural2-F"),
        "hi": ("hi-IN", "hi-IN-Neural2-A"),
        "gu": ("gu-IN", "gu-IN-Wavenet-A"),
    }

    def __init__(self) -> None:
        self.client = texttospeech.TextToSpeechClient()

    def synthesize(self, text: str, language: str) -> SynthesizedAudio:
        language_code, voice_name = self.VOICES[language]
        response = self.client.synthesize_speech(
            request={
                "input": texttospeech.SynthesisInput(text=text),
                "voice": texttospeech.VoiceSelectionParams(
                    language_code=language_code,
                    name=voice_name,
                ),
                "audio_config": texttospeech.AudioConfig(
                    audio_encoding=texttospeech.AudioEncoding.LINEAR16,
                    sample_rate_hertz=24000,
                ),
            }
        )
        return SynthesizedAudio(
            content=response.audio_content,
            mime_type="audio/wav",
            sample_rate=24000,
        )


def get_translation_provider():
    provider = current_app.extensions.get("translation_provider")
    if provider is None:
        from app.services.providers import FakeTranslationProvider

        provider = (
            FakeTranslationProvider()
            if current_app.config["PROVIDER_FAKE_MODE"]
            else GoogleTranslationProvider(current_app.config["GOOGLE_CLOUD_PROJECT"])
        )
        current_app.extensions["translation_provider"] = provider
    return provider


def get_tts_provider():
    provider = current_app.extensions.get("tts_provider")
    if provider is None:
        from app.services.providers import FakeTextToSpeechProvider

        provider = (
            FakeTextToSpeechProvider()
            if current_app.config["PROVIDER_FAKE_MODE"]
            else GoogleTextToSpeechProvider()
        )
        current_app.extensions["tts_provider"] = provider
    return provider
