"""პარამეტრები: API გასაღები, მოდელები, ცოდნის ბაზა."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY or API_KEY == "...":
    raise RuntimeError("GEMINI_API_KEY ვერ მოიძებნა. შექმენით .env ფაილი (იხ. .env.example).")

# თუ პირველი მოდელი არ პასუხობს, მეორეს ვცდით და ა.შ.
MODELS = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-flash-latest"]
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 40

END_MARKER = "[[INTERVIEW_FINISHED]]"

KNOWLEDGE_BASE = (BASE_DIR / "knowledge_base.txt").read_text(encoding="utf-8")
