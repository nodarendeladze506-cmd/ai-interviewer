"""ლოგები: შეცდომების ბეჭდვა და agent_errors.log-ში ჩაწერა."""

import logging  # Python-ის ლოგირების სისტემა
import traceback  # შეცდომის სრული კვალისთვის
from datetime import datetime  # დროის ჩასაწერად

from .settings import ERROR_LOG  # ლოგ ფაილის მისამართი


def log_error(where: str, error) -> str:
    """შეცდომას ბეჭდავს და ფაილში წერს; აბრუნებს მოკლე ტექსტს."""
    error = getattr(error, "error", error)  # თუ შიგნით არის .error, ის ავიღოთ
    is_exc = isinstance(error, BaseException)  # ნამდვილი exception არის?
    text = f"{type(error).__name__}: {error}" if is_exc else str(error)  # მოკლე ტექსტი
    detail = "".join(traceback.format_exception(error)) if is_exc else ""  # სრული კვალი
    print(f"[Agent] {where}: {text}")  # ტერმინალში ბეჭდვა
    try:  # ფაილში ჩაწერის მცდელობა
        with ERROR_LOG.open("a", encoding="utf-8") as f:  # ფაილის ბოლოში დამატება
            f.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} | {where} ===\n{text}\n{detail}")  # ჩანაწერი
    except OSError:  # ფაილი ვერ გაიხსნა
        pass  # ვაგრძელებთ ჩუმად
    return text  # ტექსტს ვაბრუნებთ (ჩატში საჩვენებლად)


class _Quiet(logging.Filter):
    """ფილტრი: "event loop blocked" გაფრთხილებებს ფაილში არ ვწერთ."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "event loop blocked" not in record.getMessage()  # False = გამოტოვება


def log_warnings_to_file() -> None:
    """LiveKit-ის გაფრთხილებებსაც ფაილში ვწერთ (ერთხელ)."""
    root = logging.getLogger()  # მთავარი logger
    if any(getattr(h, "_ai_interviewer", False) for h in root.handlers):  # უკვე დამატებულია?
        return  # მეორედ არ ვამატებთ
    handler = logging.FileHandler(ERROR_LOG, encoding="utf-8")  # ფაილში მწერი
    handler._ai_interviewer = True  # ჩვენი ნიშანი, რომ ვიცნოთ
    handler.setLevel(logging.WARNING)  # მხოლოდ WARNING და ზემოთ
    handler.addFilter(_Quiet())  # ზედმეტი ხმაურის ფილტრი
    handler.setFormatter(logging.Formatter("\n=== %(asctime)s | %(levelname)s %(name)s ===\n%(message)s"))  # ფორმატი
    root.addHandler(handler)  # მიმაგრება
