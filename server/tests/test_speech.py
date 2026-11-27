"""Gemini text-to-speech requests and responses (no network), and the scripts' transcript handling."""

import base64
import io
import urllib.error
import wave

import pytest

from app.clients import speech
from app.clients.speech import QuotaExhaustedError, SpeechClient, Turn, build_request, extract_pcm, to_wav
from app.services.content.files import ListeningFile
from scripts.listening_audio import script_text, voices_for

TURNS = [Turn("店員", "いらっしゃいませ。"), Turn("客", "コーヒーをください。"), Turn("店員", "はい。")]


def test_two_speakers_become_a_multi_speaker_request():
    body = build_request(TURNS, {"店員": "Kore", "客": "Puck"}, "speaking slowly", "gemini-3.8-flash-tts")

    assert body["generation_config"]["speech_config"] == {
        "speakers": [{"speaker": "店員", "voice": "Kore"}, {"speaker": "客", "voice": "Puck"}]
    }
    assert body["response_format"] == {"type": "audio", "mime_type": "audio/l16"}
    content = body["input"][0]["content"]
    assert [part["text"] for part in content] == ["いらっしゃいませ。", "コーヒーをください。", "はい。"]
    assert content[1]["annotations"] == [{"type": "speech_metadata", "style": "speaking slowly", "speaker": "客"}]


def test_one_speaker_uses_a_single_voice():
    body = build_request([Turn("駅", "まもなく電車がまいります。")], {"駅": "Charon"}, "calm", "m")

    assert body["generation_config"]["speech_config"] == [{"voice": "Charon"}]
    assert body["input"][0]["content"][0]["annotations"] == [{"type": "speech_metadata", "style": "calm"}]


def test_more_than_two_speakers_is_refused():
    with pytest.raises(ValueError):
        build_request([*TURNS, Turn("店長", "どうも。")], {}, "calm", "m")


def test_audio_parts_are_joined_into_a_wav():
    pcm = b"\x01\x00" * 100
    response = {
        "steps": [
            {"type": "user_input", "content": []},
            {
                "type": "model_output",
                "content": [
                    {"type": "audio", "data": base64.b64encode(pcm[:120]).decode()},
                    {"type": "text", "text": "ignored"},
                    {"type": "audio", "data": base64.b64encode(pcm[120:]).decode()},
                ],
            },
        ]
    }

    with wave.open(io.BytesIO(to_wav(extract_pcm(response)))) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 24_000)
        assert wav.readframes(wav.getnframes()) == pcm


def test_no_audio_is_an_error():
    with pytest.raises(RuntimeError):
        extract_pcm({"steps": [{"type": "model_output", "content": [{"type": "text", "text": "sorry"}]}]})


def test_a_used_up_daily_quota_fails_at_once(monkeypatch):
    calls = []

    def refuse(request, timeout):
        calls.append(request)
        body = io.BytesIO(b'{"error":{"message":"limit: 10 requests per day on Free Tier"}}')
        raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", {}, body)  # type: ignore[arg-type]

    monkeypatch.setattr(speech.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(speech.time, "sleep", lambda seconds: pytest.fail("a daily quota shouldn't be retried"))

    with pytest.raises(QuotaExhaustedError):
        SpeechClient("key").synthesize(TURNS, {"店員": "Kore", "客": "Puck"}, "calm")
    assert len(calls) == 1


def test_speakers_get_default_voices_and_the_script_names_them():
    item = ListeningFile.model_validate(
        {
            "key": "cafe",
            "title": "At the café",
            "audio": "listening/n5/cafe.mp3",
            "questions": [{"question": "何を買いますか。", "options": ["お茶", "コーヒー"], "answer": "コーヒー"}],
            "fillIn": {"lines": ["のみもの：{{コーヒー}}"]},
            "transcript": [{"speaker": t.speaker, "text": t.text} for t in TURNS],
            "voices": {"客": "Aoede"},
        }
    )

    assert voices_for(item) == {"店員": "Kore", "客": "Aoede"}
    assert script_text(item) == "At the café\n\n店員：いらっしゃいませ。\n客：コーヒーをください。\n店員：はい。\n"
