"""CV (resume) reading: turns an uploaded file into plain text."""

import base64
import binascii
import html
import io
import re
import zipfile
from pathlib import Path

from fastapi import HTTPException

from app.config import MAX_CV_BYTES, MAX_CV_CHARS, MODELS
from app.gemini import generate, parts_text

GEMINI_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
ALLOWED = set(GEMINI_TYPES) | {".docx", ".txt"}

CV_INSTRUCTION = """შენ ხარ დოკუმენტის წამკითხველი. გადმოწერე ამ CV-ს (რეზიუმეს) მთელი შინაარსი სუფთა ტექსტად:
სახელი, კონტაქტის გარდა ყველა სექცია (გამოცდილება, განათლება, უნარები, პროექტები, ენები და ა.შ.).
არაფერი დაამატო, არ შეაფასო და არ შეამოკლო. დაწერე იმ ენაზე, რა ენაზეც CV-ა."""


def _docx_text(raw: bytes) -> str:
    """Read the text of a .docx file (Word) without extra libraries."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def extract_cv_text(filename: str, data_b64: str) -> str:
    """Return the CV text from a base64-encoded file (PDF, DOCX, TXT or image)."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(status_code=400, detail="CV-ს ფორმატი არ არის მხარდაჭერილი. გამოიყენეთ PDF, DOCX, TXT ან სურათი.")
    try:
        raw = base64.b64decode(data_b64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="CV ფაილი დაზიანებულია.")
    if not raw or len(raw) > MAX_CV_BYTES:
        raise HTTPException(status_code=400, detail="CV ფაილი ცარიელია ან 5 MB-ზე დიდია.")

    try:
        if ext == ".txt":
            text = raw.decode("utf-8", "replace")
        elif ext == ".docx":
            text = _docx_text(raw)
        else:
            body = {
                "system_instruction": {"parts": [{"text": CV_INSTRUCTION}]},
                "contents": [{"role": "user", "parts": [
                    {"inline_data": {"mime_type": GEMINI_TYPES[ext], "data": data_b64}},
                    {"text": "გადმოწერე ეს CV ტექსტად."},
                ]}],
                "generationConfig": {"temperature": 0},
            }
            text = generate(MODELS, body, parts_text, "CV")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="CV-ს წაკითხვა ვერ მოხერხდა. სცადეთ სხვა ფორმატი (მაგ. PDF).")

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 20:
        raise HTTPException(status_code=400, detail="CV-ში ტექსტი ვერ მოიძებნა.")
    return text[:MAX_CV_CHARS]
