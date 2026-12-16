"""Latency and quality metrics: ASR, LLM (TTFT), TTS, E2E and WER, with P50 / P95 / P99."""

import json
import math
import re
import threading
from datetime import datetime, timezone

from app.config import BASE_DIR

METRICS_FILE = BASE_DIR / "metrics.jsonl"

STAGES = {
    "asr": "ASR Latency — ხმა → ტექსტი",
    "llm": "TTFT / LLM — პასუხის დრო",
    "tts": "TTS Latency — ტექსტი → ხმა",
    "e2e_text": "E2E — ⏹ → AI-ს ტექსტი",
    "e2e": "E2E Latency — ⏹ → AI-ს ხმა",
    "cv": "CV-ს წაკითხვა",
    "lk_eou": "LiveKit: ლაპარაკის დასრულების აღმოჩენა (EOU)",
    "lk_asr": "LiveKit: ASR — ხმა → ტექსტი",
    "lk_ttft": "LiveKit: TTFT — პირველი სიტყვა",
    "lk_tts": "LiveKit: TTS — პირველი ხმა (TTFB)",
    "lk_e2e": "LiveKit: E2E — გაჩუმება → AI იწყებს ლაპარაკს",
}
STAGE_ALIASES = {"stt": "asr"}

_lock = threading.Lock()
_records: list[dict] = []


def _load() -> None:
    """Read earlier measurements from metrics.jsonl (if the file exists)."""
    if not METRICS_FILE.exists():
        return
    for line in METRICS_FILE.read_text(encoding="utf-8").splitlines():
        try:
            _records.append(json.loads(line))
        except ValueError:
            continue


def _save(item: dict) -> None:
    """Keep the measurement in memory and append it to metrics.jsonl."""
    with _lock:
        _records.append(item)
        try:
            with METRICS_FILE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        except OSError as exc:
            print(f"[Metrics] ფაილში ჩაწერა ვერ მოხერხდა: {exc}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record(stage: str, ms: float, model: str = "") -> None:
    """Save one latency measurement (milliseconds) for a stage: asr, llm, tts, e2e, e2e_text, cv."""
    stage = STAGE_ALIASES.get(stage.lower(), stage.lower())
    _save({"time": _now(), "stage": stage, "ms": round(ms), "model": model})


def normalize(text: str) -> list[str]:
    """Lowercase, drop punctuation and split into words (Georgian and Latin)."""
    return re.sub(r"[^\w\s]|_", " ", text.lower()).split()


def word_errors(reference: list[str], hypothesis: list[str]) -> int:
    """Minimum number of substituted, deleted and inserted words (Levenshtein distance on words)."""
    previous = list(range(len(hypothesis) + 1))
    for i, ref_word in enumerate(reference, 1):
        current = [i] + [0] * len(hypothesis)
        for j, hyp_word in enumerate(hypothesis, 1):
            current[j] = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (ref_word != hyp_word),
            )
        previous = current
    return previous[-1]


def record_wer(reference: str, hypothesis: str) -> dict:
    """Compare the spoken (reference) text with the recognized one, save and return the WER."""
    ref_words, hyp_words = normalize(reference), normalize(hypothesis)
    errors = word_errors(ref_words, hyp_words)
    words = max(len(ref_words), 1)
    item = {
        "time": _now(),
        "stage": "wer",
        "errors": errors,
        "words": words,
        "wer": round(errors / words * 100, 1),
        "reference": reference,
        "hypothesis": hypothesis,
    }
    _save(item)
    return item


def percentile(values: list[float], p: float) -> float:
    """P-th percentile with linear interpolation (P50 = median)."""
    data = sorted(values)
    k = (len(data) - 1) * p / 100
    low = math.floor(k)
    high = min(low + 1, len(data) - 1)
    return data[low] + (data[high] - data[low]) * (k - low)


def summary() -> dict:
    """P50 / P95 / P99, average and count for every stage, plus overall WER."""
    with _lock:
        records = list(_records)

    stages = []
    for key in list(STAGES) + sorted({r["stage"] for r in records} - set(STAGES) - {"wer"}):
        values = [r["ms"] for r in records if r.get("stage") == key and "ms" in r]
        if not values:
            continue
        models = [r.get("model") for r in records if r.get("stage") == key and r.get("model")]
        stages.append({
            "stage": key,
            "name": STAGES.get(key, key),
            "count": len(values),
            "p50": round(percentile(values, 50)),
            "p95": round(percentile(values, 95)),
            "p99": round(percentile(values, 99)),
            "avg": round(sum(values) / len(values)),
            "model": models[-1] if models else "",
        })

    wer_items = [r for r in records if r.get("stage") == "wer"]
    total_words = sum(r["words"] for r in wer_items)
    total_errors = sum(r["errors"] for r in wer_items)
    return {
        "stages": stages,
        "wer": {
            "samples": len(wer_items),
            "words": total_words,
            "errors": total_errors,
            "wer": round(total_errors / total_words * 100, 1) if total_words else None,
            "recent": wer_items[-10:][::-1],
        },
    }


_load()
