"""ტექსტის გასუფთავება: END_MARKER და Markdown სიმბოლოები არ უნდა წაიკითხოს."""

import re  # რეგულარული გამოსახულებები

from .settings import END_MARKER  # დასრულების ნიშანი

MARKDOWN = re.compile(r"[*#_`>]")  # Markdown სიმბოლოები, რომლებსაც ვშლით


def _hold_back(pending: str) -> tuple[str, str]:
    """ყოფს (მზა, შენახული): END_MARKER-ის შესაძლო დასაწყისს ვინახავთ შემდეგ ნაჭრამდე."""
    pending = pending.replace(END_MARKER, "")  # სრულ ნიშანს ვშლით
    for size in range(len(END_MARKER) - 1, 0, -1):  # გრძლიდან მოკლემდე
        if pending.endswith(END_MARKER[:size]):  # ბოლო ნიშნის დასაწყისს ჰგავს?
            return pending[:-size], pending[-size:]  # მას ჯერ არ ვაგზავნით
    return pending, ""  # ყველაფერი მზადაა


async def clean_text(text):
    """LLM-ის ტექსტს ნაჭრებად ასუფთავებს, სანამ ითქმება ან ჩატში გამოჩნდება."""
    pending = ""  # ჯერ გაუგზავნელი ტექსტი
    async for chunk in text:  # ყოველი ახალი ნაჭერი
        pending += str(chunk)  # ვამატებთ
        ready, pending = _hold_back(pending)  # ვყოფთ მზა/შენახულად
        if ready:  # რაიმე მზადაა?
            yield MARKDOWN.sub("", ready)  # Markdown-ის გარეშე ვაგზავნით
    rest = pending.replace(END_MARKER, "")  # ბოლოს დარჩენილი
    if rest:  # თუ რამე დარჩა
        yield MARKDOWN.sub("", rest)  # ისიც გავაგზავნოთ
