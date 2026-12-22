"""Settings: API key, models, knowledge base, sample vacancy."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")
API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
if not API_KEY or API_KEY == "...":
    raise RuntimeError("GEMINI_API_KEY ვერ მოიძებნა. შექმენით .env ფაილი (იხ. .env.example).")

def _env(name: str) -> str:
    value = (os.getenv(name) or "").strip()
    return "" if value == "..." else value


LIVEKIT_URL = _env("LIVEKIT_URL")
LIVEKIT_API_KEY = _env("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = _env("LIVEKIT_API_SECRET")
DATABASE_URL = _env("DATABASE_URL")
VOICE_THRESHOLD = float(_env("VOICE_THRESHOLD") or "0.50")
SUPABASE_URL = _env("SUPABASE_URL").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = _env("SUPABASE_PUBLISHABLE_KEY")
if not (SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY):
    print("[Config] SUPABASE_URL / SUPABASE_PUBLISHABLE_KEY არ არის დაყენებული: HR-ის ფუნქციები დაბლოკილია.")

MODELS = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-flash-latest"]
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 40

TTS_MODELS = ["gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
TTS_VOICE = "Kore"
MAX_AUDIO_BYTES = 8 * 1024 * 1024
MAX_CV_BYTES = 5 * 1024 * 1024
MAX_CV_CHARS = 15000

END_MARKER = "[[INTERVIEW_FINISHED]]"

KNOWLEDGE_BASE = (BASE_DIR / "knowledge_base.txt").read_text(encoding="utf-8")
SAMPLE_VACANCY = (BASE_DIR / "sample_vacancy.txt").read_text(encoding="utf-8")
