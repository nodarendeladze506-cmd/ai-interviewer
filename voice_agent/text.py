"""Text cleanup: END_MARKER and Markdown symbols must never be spoken."""

import re

from .settings import END_MARKER

MARKDOWN = re.compile(r"[*#_`>]")


def _hold_back(pending: str) -> tuple[str, str]:
    """Split text into (ready, kept): keep a possible start of END_MARKER until the next chunk."""
    pending = pending.replace(END_MARKER, "")
    for size in range(len(END_MARKER) - 1, 0, -1):
        if pending.endswith(END_MARKER[:size]):
            return pending[:-size], pending[-size:]
    return pending, ""


async def clean_text(text):
    """Remove END_MARKER and Markdown symbols from the LLM text before it is spoken or shown."""
    pending = ""
    async for chunk in text:
        pending += str(chunk)
        ready, pending = _hold_back(pending)
        if ready:
            yield MARKDOWN.sub("", ready)
    rest = pending.replace(END_MARKER, "")
    if rest:
        yield MARKDOWN.sub("", rest)
