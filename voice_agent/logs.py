"""Logging: print errors and append them to agent_errors.log."""

import logging
import traceback
from datetime import datetime

from .settings import ERROR_LOG


def log_error(where: str, error) -> str:
    """Print the error, append it to agent_errors.log and return a short text."""
    error = getattr(error, "error", error)
    is_exc = isinstance(error, BaseException)
    text = f"{type(error).__name__}: {error}" if is_exc else str(error)
    detail = "".join(traceback.format_exception(error)) if is_exc else ""
    print(f"[Agent] {where}: {text}")
    try:
        with ERROR_LOG.open("a", encoding="utf-8") as f:
            f.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} | {where} ===\n{text}\n{detail}")
    except OSError:
        pass
    return text


class _Quiet(logging.Filter):
    """Skip the noisy "event loop blocked" warnings."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "event loop blocked" not in record.getMessage()


def log_warnings_to_file() -> None:
    """Also write LiveKit warnings and errors to agent_errors.log (added once)."""
    root = logging.getLogger()
    if any(getattr(h, "_ai_interviewer", False) for h in root.handlers):
        return
    handler = logging.FileHandler(ERROR_LOG, encoding="utf-8")
    handler._ai_interviewer = True
    handler.setLevel(logging.WARNING)
    handler.addFilter(_Quiet())
    handler.setFormatter(logging.Formatter("\n=== %(asctime)s | %(levelname)s %(name)s ===\n%(message)s"))
    root.addHandler(handler)
