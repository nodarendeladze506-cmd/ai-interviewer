"""პარამეტრები: .env-ის მნიშვნელობები და მუდმივები ერთ ადგილას."""

import os  # გარემოს ცვლადების (.env) წასაკითხად
from pathlib import Path  # ფაილების მისამართებისთვის

from dotenv import load_dotenv  # .env ფაილის ჩამტვირთავი

BASE_DIR = Path(__file__).resolve().parent.parent  # პროექტის ძირი (voice_agent-ის მშობელი საქაღალდე)
load_dotenv(BASE_DIR / ".env")  # .env-ის ჩატვირთვა ძირიდან
ERROR_LOG = BASE_DIR / "agent_errors.log"  # სად ჩაიწეროს შეცდომები

APP_URL = (os.getenv("APP_URL") or "http://127.0.0.1:8000").strip().rstrip("/")  # FastAPI აპის მისამართი
AGENT_SECRET = (os.getenv("LIVEKIT_API_SECRET") or "").strip()  # საიდუმლო, რომლითაც აპი აგენტს ცნობს
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()  # Gemini გასაღები (მხოლოდ LIVE_LLM=google-ისთვის)
LIVE_LLM = (os.getenv("LIVE_LLM") or "app").strip().lower()  # "app" = ჩვენი აპით, "google" = პირდაპირ
LLM_MODELS = [  # მოდელების სია google რეჟიმისთვის
    m.strip()  # თითოეულ სახელს ზედმეტ სივრცეებს ვაშორებთ
    for m in (os.getenv("LIVE_LLM_MODELS") or "gemini-flash-lite-latest,gemini-flash-latest").split(",")  # მძიმით ვყოფთ
    if m.strip()  # ცარიელებს ვტოვებთ გარეთ
]

AGENT_NAME = "interviewer"  # აგენტის სახელი (live.py-შიც იგივე უნდა იყოს)
END_MARKER = "[[INTERVIEW_FINISHED]]"  # ნიშანი, რომ გასაუბრება დასრულდა
GREETING = "გამარჯობა, მზად ვარ გასაუბრების დასაწყებად."  # პირველი "მომხმარებლის" ფრაზა
TTS_SAMPLE_RATE = 24000  # TTS ხმის სიხშირე (Hz)
STT_SAMPLE_RATE = 16000  # STT-სთვის გაგზავნილი ხმის სიხშირე (Hz)
MIN_SPEECH_SECONDS = 0.6  # ამაზე მოკლე ხმას არ ვაგზავნით STT-ზე
TTS_PAUSE_SECONDS = 120  # TTS-ის შეცდომის შემდეგ რამდენი წამი ვდუმვართ
READ_CHARS_PER_SECOND = 18  # კითხვის სიჩქარე (სიჩუმის სიგრძის გამოსათვლელად)

USER_METRICS = {"end_of_turn_delay": "lk_eou", "transcription_delay": "lk_asr"}  # კანდიდატის მეტრიკები
AGENT_METRICS = {"llm_node_ttft": "lk_ttft", "tts_node_ttfb": "lk_tts", "e2e_latency": "lk_e2e"}  # AI-ს მეტრიკები
