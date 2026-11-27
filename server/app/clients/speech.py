"""
Gemini text-to-speech (the Interactions API), used offline by scripts/listening_audio.py to voice listening
transcripts. One request voices a whole transcript; Gemini allows at most two speakers per request.
"""

import base64
import io
import json
import time
import urllib.error
import urllib.request
import wave
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.8-flash-tts"
SAMPLE_RATE = 24_000  # raw PCM: 16-bit signed little-endian, mono
MAX_SPEAKERS = 2

# Gemini's prebuilt voices.
VOICES = frozenset(
    {
        "Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede", "Callirrhoe", "Autonoe",
        "Enceladus", "Iapetus", "Umbriel", "Algieba", "Despina", "Erinome", "Algenib", "Rasalgethi",
        "Laomedeia", "Achernar", "Alnilam", "Schedar", "Gacrux", "Pulcherrima", "Achird", "Zubenelgenubi",
        "Vindemiatrix", "Sadachbia", "Sadaltager", "Sulafat",
    }
)  # fmt: skip
DEFAULT_VOICES = ("Kore", "Puck")  # for the first and second speaker when a transcript names none


@dataclass(frozen=True)
class Turn:
    speaker: str
    text: str


def build_request(turns: Sequence[Turn], voices: Mapping[str, str], style: str, model: str) -> dict[str, Any]:
    """The request body; `voices` maps every speaker in `turns` to a prebuilt voice."""
    speakers = list(dict.fromkeys(turn.speaker for turn in turns))
    if not 1 <= len(speakers) <= MAX_SPEAKERS:
        raise ValueError(f"a transcript needs 1 to {MAX_SPEAKERS} speakers, not {len(speakers)}")
    single = len(speakers) == 1

    def annotation(turn: Turn) -> dict[str, str]:
        return {"type": "speech_metadata", "style": style} | ({} if single else {"speaker": turn.speaker})

    speech_config: Any = (
        [{"voice": voices[speakers[0]]}]
        if single
        else {"speakers": [{"speaker": speaker, "voice": voices[speaker]} for speaker in speakers]}
    )
    return {
        "model": model,
        "input": [
            {
                "type": "user_input",
                "content": [{"type": "text", "text": turn.text, "annotations": [annotation(turn)]} for turn in turns],
            }
        ],
        "response_format": {"type": "audio", "mime_type": "audio/l16"},
        "generation_config": {"speech_config": speech_config},
    }


def extract_pcm(response: Mapping[str, Any]) -> bytes:
    """The raw PCM of every audio part of the model's output, in order."""
    parts = [
        base64.b64decode(item["data"])
        for step in response.get("steps", [])
        if step.get("type") == "model_output"
        for item in step.get("content", [])
        if item.get("type") == "audio"
    ]
    if not parts:
        raise RuntimeError("Gemini returned no audio")
    return b"".join(parts)


def to_wav(pcm: bytes) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)
    return buffer.getvalue()


class QuotaExhaustedError(RuntimeError):
    """The key's daily quota is used up; retrying before it resets is pointless."""


class SpeechClient:
    def __init__(self, api_key: str, model: str = DEFAULT_MODEL, retries: int = 3) -> None:
        self.api_key, self.model, self.retries = api_key, model, retries

    def synthesize(self, turns: Sequence[Turn], voices: Mapping[str, str], style: str) -> bytes:
        """
        A WAV file of the transcript. Rate limits (429) and server errors are retried with a backoff, except a
        used-up daily quota, which raises QuotaExhaustedError at once.
        """
        body = json.dumps(build_request(turns, voices, style, self.model)).encode()
        for attempt in range(self.retries + 1):
            request = urllib.request.Request(
                URL,
                data=body,
                headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=180) as response:
                    return to_wav(extract_pcm(json.loads(response.read().decode())))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode()[:500]
                if exc.code == 429 and "per day" in detail:
                    raise QuotaExhaustedError(f"Gemini error 429: {detail}") from exc
                if (exc.code == 429 or exc.code >= 500) and attempt < self.retries:
                    time.sleep(10 * 2**attempt)
                    continue
                raise RuntimeError(f"Gemini error {exc.code}: {detail}") from exc
        raise AssertionError("unreachable")
