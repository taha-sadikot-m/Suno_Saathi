import asyncio
from types import SimpleNamespace

from agent.worker import CallPipeline
from app.models.enums import DEEPGRAM_LANGUAGES


def test_agent_metadata_is_untrusted_json():
    valid = SimpleNamespace(metadata='{"preferred_language":"hi"}')
    invalid = SimpleNamespace(metadata="{not-json")
    assert CallPipeline.metadata(valid) == {"preferred_language": "hi"}
    assert CallPipeline.metadata(invalid) == {}


def test_deepgram_language_map_includes_gujarati():
    assert DEEPGRAM_LANGUAGES["en"] == "en-US"
    assert DEEPGRAM_LANGUAGES["hi"] == "hi"
    assert DEEPGRAM_LANGUAGES["gu"] == "gu"


def test_agent_translation_skips_same_language_and_measures_provider():
    pipeline = CallPipeline.__new__(CallPipeline)
    calls = []

    class Translator:
        def translate(self, text, source, target):
            calls.append((text, source, target))
            return "नमस्ते"

    pipeline.translation = Translator()
    same, same_latency = asyncio.run(pipeline.translate("hello", "en", "en"))
    translated, latency = asyncio.run(
        pipeline.translate("hello", "en", "gu")
    )
    assert same == "hello"
    assert same_latency is None
    assert translated == "नमस्ते"
    assert latency >= 0
    assert calls == [("hello", "en", "gu")]


def test_agent_rejects_malformed_or_disallowed_typed_packets():
    pipeline = CallPipeline.__new__(CallPipeline)
    participant = SimpleNamespace(
        identity="user-1",
        metadata='{"speaking_ability":"can_speak"}',
    )
    malformed = SimpleNamespace(
        participant=participant,
        topic="typed_message",
        data=b"not-json",
    )
    disallowed = SimpleNamespace(
        participant=participant,
        topic="typed_message",
        data=b'{"version":1,"type":"typed_message","text":"hello"}',
    )
    asyncio.run(pipeline.handle_typed_message(malformed))
    asyncio.run(pipeline.handle_typed_message(disallowed))
