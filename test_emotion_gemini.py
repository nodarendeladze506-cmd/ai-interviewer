"""Research only: ask Gemini which emotion it hears in a recording (never used on candidates).

Uses GEMINI_API_KEY from .env. Run (with .venv-agent active):
    python test_emotion_gemini.py calm.m4a happy.m4a angry.m4a sad.m4a
"""

import base64
import http.client
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import wave

import av
import numpy as np
from dotenv import load_dotenv

load_dotenv()
API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
MODEL = "gemini-flash-latest"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
SAMPLE_RATE = 16000
RETRIES = 3

PROMPT = """Listen to the speaker's TONE OF VOICE only (pitch, loudness, speed, energy).
Ignore the meaning of the words: the sentence is the same in every recording.
Choose exactly one emotion: neutral, happy, angry, sad.
Answer as JSON: {"emotion": "...", "confidence": 0-100, "reason": "one short sentence in English"}"""


def to_wav(path: str) -> bytes:
    """Audio file -> mono 16 kHz WAV bytes."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    parts = []
    with av.open(path) as container:
        for frame in container.decode(audio=0):
            for out in resampler.resample(frame):
                parts.append(out.to_ndarray().reshape(-1))
    for out in resampler.resample(None):
        parts.append(out.to_ndarray().reshape(-1))
    pcm = np.concatenate(parts).astype(np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()


def ask_gemini(path: str) -> dict:
    """Send the recording and the question, return Gemini's JSON answer."""
    body = {
        "contents": [{"parts": [
            {"text": PROMPT},
            {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(to_wav(path)).decode("ascii")}},
        ]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
    )
    for attempt in range(1, RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=90) as resp:
                data = json.load(resp)
            return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
        except urllib.error.HTTPError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            if attempt == RETRIES:
                raise
            print(f"  {path}: connection problem ({type(exc).__name__}), retry {attempt}/{RETRIES - 1}...")
            time.sleep(3 * attempt)


if not API_KEY:
    sys.exit("GEMINI_API_KEY is missing in .env")
for path in sys.argv[1:]:
    try:
        answer = ask_gemini(path)
        print(f"{path}: {str(answer.get('emotion', '?')).upper()} {answer.get('confidence', '?')}% — {answer.get('reason', '')}")
    except urllib.error.HTTPError as exc:
        print(f"{path}: HTTP {exc.code} {exc.read().decode('utf-8', 'replace')[:200]}")
    except Exception as exc:
        print(f"{path}: failed ({type(exc).__name__}: {exc})")
    time.sleep(2)
