"""Gemini client (REST API, v1beta) with model fallback."""

import json
import urllib.error
import urllib.request
from typing import Any, Callable

from fastapi import HTTPException

from app.config import API_KEY, API_URL, MODELS, TIMEOUT_SECONDS
from app.prompts import SYSTEM_INSTRUCTION


def generate(models: list[str], body: dict, extract: Callable[[list[dict]], Any], label: str) -> Any:
    """Try each model in order; return extract(parts) from the first one that gives a usable result."""
    data_bytes = json.dumps(body).encode("utf-8")
    last_error = "უცნობი შეცდომა"
    for model in models:
        req = urllib.request.Request(
            API_URL.format(model=model),
            data=data_bytes,
            headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            result = extract(parts)
            if result is not None:
                print(f"[Gemini {label}] OK: {model}")
                return result
            last_error = f"{model}: ცარიელი პასუხი"
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            last_error = f"{model}: HTTP {exc.code} {detail}"
        except Exception as exc:
            last_error = f"{model}: {exc}"
        print(f"[Gemini {label}] შეცდომა -> {last_error}")

    raise HTTPException(status_code=502, detail=f"Gemini-მ ვერ უპასუხა. სცადეთ ცოტა ხანში. ({last_error})")


def parts_text(parts: list[dict]) -> str | None:
    """Join the text of all parts; None if empty."""
    text = "".join(p.get("text", "") for p in parts).strip()
    return text or None


def call_gemini(history: list[dict]) -> str:
    """Send the conversation history to Gemini and return the reply text."""
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": history,
        "generationConfig": {"temperature": 0.7},
    }
    return generate(MODELS, body, parts_text, "LLM")
