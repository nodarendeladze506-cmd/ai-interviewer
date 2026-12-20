"""Settings: values from .env and constants in one place."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
ERROR_LOG = BASE_DIR / "agent_errors.log"

APP_URL = (os.getenv("APP_URL") or "http://127.0.0.1:8000").strip().rstrip("/")
AGENT_SECRET = (os.getenv("LIVEKIT_API_SECRET") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
LIVE_LLM = (os.getenv("LIVE_LLM") or "app").strip().lower()
LLM_MODELS = [m.strip() for m in (os.getenv("LIVE_LLM_MODELS") or "gemini-flash-lite-latest,gemini-flash-latest").split(",") if m.strip()]

AGENT_NAME = "interviewer"
END_MARKER = "[[INTERVIEW_FINISHED]]"
GREETING = "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად."
TTS_SAMPLE_RATE = 24000
STT_SAMPLE_RATE = 16000
MIN_SPEECH_SECONDS = 0.6
TTS_PAUSE_SECONDS = 120
READ_CHARS_PER_SECOND = 18

USER_METRICS = {"end_of_turn_delay": "lk_eou", "transcription_delay": "lk_asr"}
AGENT_METRICS = {"llm_node_ttft": "lk_ttft", "tts_node_ttfb": "lk_tts", "e2e_latency": "lk_e2e"}

VOICEPRINT = (os.getenv("VOICEPRINT") or "on").strip().lower() == "on"
VOICE_THRESHOLD = float(os.getenv("VOICE_THRESHOLD") or "0.50")
VOICE_MIN_SECONDS = 2.0
EMOTION_TEST = (os.getenv("EMOTION_TEST") or "off").strip().lower() == "on"
