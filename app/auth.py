"""Admin (HR) protection: endpoints with candidate data need the admin password."""

import secrets
from urllib.parse import unquote

from fastapi import Header, HTTPException

from app.config import ADMIN_PASSWORD


def require_admin(x_admin_password: str = Header(default="")) -> None:
    """FastAPI dependency (like a NestJS Guard): 401 unless the X-Admin-Password header is correct."""
    if not ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="ადმინის პაროლი არ არის დაყენებული (ADMIN_PASSWORD .env-ში).")
    given = unquote(x_admin_password).encode("utf-8")
    if not given or not secrets.compare_digest(given, ADMIN_PASSWORD.encode("utf-8")):
        raise HTTPException(status_code=401, detail="არასწორი ადმინის პაროლი.")
