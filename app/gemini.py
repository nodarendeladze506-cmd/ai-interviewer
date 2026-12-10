"""Gemini client (REST API, v1beta) with model fallback."""

import json
import urllib.error
import urllib.request

from fastapi import HTTPException

from app.config import API_KEY, API_URL, MODELS, TIMEOUT_SECONDS
from app.prompts import SYSTEM_INSTRUCTION


def call_gemini(history: list[dict]) -> str:
    """Send the conversation history to Gemini and return the reply text."""
    body = json.dumps({
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": history,
        "generationConfig": {"temperature": 0.7},
    }).encode("utf-8")

    last_error = "უცნობი შეცდომა"
    for model in MODELS:
        req = urllib.request.Request(
            API_URL.format(model=model),
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()
            if text:
                print(f"[Gemini] OK: {model}")
                return text
            last_error = f"{model}: ცარიელი პასუხი"
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            last_error = f"{model}: HTTP {exc.code} {detail}"
        except Exception as exc:
            last_error = f"{model}: {exc}"
        print(f"[Gemini] შეცდომა -> {last_error}")

    raise HTTPException(status_code=502, detail=f"Gemini-მ ვერ უპასუხა. სცადეთ ცოტა ხანში. ({last_error})")
