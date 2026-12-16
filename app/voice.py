"""Voice: speech-to-text (STT) and text-to-speech (TTS) with Gemini."""

import base64
import io
import re
import wave

from app.config import MODELS, TTS_MODELS, TTS_VOICE
from app.gemini import generate, parts_text

SILENCE = "[[SILENCE]]"

STT_INSTRUCTION = f"""შენ ხარ მეტყველების ამომცნობი (speech-to-text).
ჩაწერე აუდიოში ნათქვამი სიტყვასიტყვით, ქართული ანბანით. ტექნიკური ტერმინები (Python, FastAPI, SQL და ა.შ.)
დაწერე ლათინურად, როგორც იწერება. არაფერი დაამატო, არ უპასუხო და არ შეასწორო შინაარსი.
თუ აუდიოში მეტყველება არ ისმის, დაწერე მხოლოდ: {SILENCE}"""


PROMPT_ECHOES = ("ჩაწერე ეს აუდიო", "მეტყველების ამომცნობი")
"""Gemini sometimes repeats our own instruction when the audio is silence or noise: treat that as silence."""


def transcribe(audio_b64: str, mime_type: str) -> str:
    """Return the text spoken in the audio ("" if nothing was said)."""
    body = {
        "system_instruction": {"parts": [{"text": STT_INSTRUCTION}]},
        "contents": [{
            "role": "user",
            "parts": [
                {"inline_data": {"mime_type": mime_type, "data": audio_b64}},
                {"text": "ჩაწერე ეს აუდიო ტექსტად."},
            ],
        }],
        "generationConfig": {"temperature": 0},
    }
    text = generate(MODELS, body, parts_text, "STT")
    if SILENCE in text or any(echo in text for echo in PROMPT_ECHOES):
        return ""
    return text


def _audio_part(parts: list[dict]) -> tuple[bytes, int] | None:
    """Extract raw PCM bytes and sample rate from a TTS response."""
    for p in parts:
        inline = p.get("inlineData") or p.get("inline_data")
        if inline and inline.get("data"):
            mime = inline.get("mimeType") or inline.get("mime_type") or ""
            match = re.search(r"rate=(\d+)", mime)
            return base64.b64decode(inline["data"]), int(match.group(1)) if match else 24000
    return None


def synthesize(text: str) -> bytes:
    """Turn text into speech and return it as a WAV file."""
    body = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": TTS_VOICE}}},
        },
    }
    pcm, rate = generate(TTS_MODELS, body, _audio_part, "TTS")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm)
    return buffer.getvalue()
