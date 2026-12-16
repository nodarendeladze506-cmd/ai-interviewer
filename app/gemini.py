"""Gemini client (REST API, v1beta) with model fallback and retries."""

import json
import socket
import ssl
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from fastapi import HTTPException

from app.config import API_KEY, API_URL, MODELS, TIMEOUT_SECONDS
from app.metrics import record

MAX_TOTAL_SECONDS = 90          
RETRY_STATUS = {500, 503, 504} 


def _post(url: str, data_bytes: bytes, timeout: float) -> dict:
    """Send one POST request to Gemini and return the JSON answer."""
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parts(data: dict) -> list[dict] | None:
    """Get "parts" from the answer; None if Gemini returned no content (e.g. blocked or cut off)."""
    candidates = data.get("candidates") or []
    if not candidates:
        return None
    return (candidates[0].get("content") or {}).get("parts")


def _why_empty(data: dict) -> str:
    """Short reason why the answer has no content."""
    block = (data.get("promptFeedback") or {}).get("blockReason")
    if block:
        return f"დაბლოკილია ({block})"
    candidates = data.get("candidates") or [{}]
    return f"ცარიელი პასუხი ({candidates[0].get('finishReason', 'უცნობი მიზეზი')})"


def generate(models: list[str], body: dict, extract: Callable[[list[dict]], Any], label: str) -> Any:
    """Try each model in order (with one retry on network/server errors); return extract(parts)."""
    data_bytes = json.dumps(body).encode("utf-8")
    started = time.monotonic()
    kinds: set[str] = set()        
    last_error = "უცნობი შეცდომა"

    for model in models:
        for attempt in (1, 2):      
            left = MAX_TOTAL_SECONDS - (time.monotonic() - started)
            if left < 5:
                break               
            retry = False
            try:
                data = _post(API_URL.format(model=model), data_bytes, min(TIMEOUT_SECONDS, left))
                parts = _parts(data)
                result = extract(parts) if parts else None
                if result is not None:
                    elapsed_ms = (time.monotonic() - started) * 1000
                    print(f"[Gemini {label}] OK: {model} ({elapsed_ms:.0f} ms)")
                    record(label, elapsed_ms, model)
                    return result
                last_error = f"{model}: {_why_empty(data)}"
                kinds.add("other")
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:200]
                last_error = f"{model}: HTTP {exc.code} {detail}"
                if exc.code == 429:
                    kinds.add("quota")            
                else:
                    kinds.add("other")
                    retry = exc.code in RETRY_STATUS
            except (urllib.error.URLError, ssl.SSLError, socket.timeout, TimeoutError, ConnectionError) as exc:
                last_error = f"{model}: {exc}"
                kinds.add("network")               
                retry = True
            except Exception as exc:
                last_error = f"{model}: {exc}"
                kinds.add("other")

            print(f"[Gemini {label}] შეცდომა (ცდა {attempt}) -> {last_error}")
            if not retry:
                break
            time.sleep(1.5)

    if kinds == {"quota"}:
        message = "Gemini-ს უფასო ლიმიტი ამოიწურა. სცადეთ მოგვიანებით (ლიმიტი ყოველდღე აღდგება)."
    elif "network" in kinds:
        message = "Gemini-სთან კავშირი გაწყდა. შეამოწმეთ ინტერნეტი და სცადეთ თავიდან."
    else:
        message = "Gemini-მ ვერ უპასუხა. სცადეთ ცოტა ხანში."
    raise HTTPException(status_code=502, detail=f"{message} ({last_error[:150]})")


def parts_text(parts: list[dict]) -> str | None:
    """Join the text of all parts; None if empty."""
    text = "".join(p.get("text", "") for p in parts).strip()
    return text or None


def call_gemini(history: list[dict], instruction: str) -> str:
    """Send the system instruction and conversation history to Gemini and return the reply text."""
    body = {
        "system_instruction": {"parts": [{"text": instruction}]},
        "contents": history,
        "generationConfig": {"temperature": 0.7},
    }
    return generate(MODELS, body, parts_text, "LLM")
