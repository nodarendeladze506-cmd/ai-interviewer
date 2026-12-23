"""HR protection with Supabase Auth: the browser signs in at Supabase and sends its JWT; we check it with Supabase's public keys (JWKS)."""

from functools import lru_cache

import jwt
from fastapi import Header, HTTPException

from app.config import SUPABASE_URL

HR_ROLE = "hr"
ALGORITHMS = ["ES256", "RS256"]


@lru_cache(maxsize=1)
def jwks_client() -> jwt.PyJWKClient:
    """Downloads Supabase's public keys once and keeps them for an hour."""
    return jwt.PyJWKClient(f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=3600)


def verify_token(token: str) -> dict:
    """Signature (Supabase public key), expiry, audience and issuer; returns the token's claims."""
    key = jwks_client().get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        key.key,
        algorithms=ALGORITHMS,
        audience="authenticated",
        issuer=f"{SUPABASE_URL}/auth/v1",
    )


def _claims(token: str) -> dict:
    """Check a Supabase token and turn its errors into clear HTTP errors."""
    try:
        claims = verify_token(token)
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(status_code=503, detail="Supabase-თან კავშირი ვერ მოხერხდა. სცადეთ თავიდან.")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="სესიას ვადა გაუვიდა. შედით თავიდან.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="არასწორი სესია. შედით თავიდან.")
    return claims


def optional_user(authorization: str = Header(default="")) -> dict | None:
    """FastAPI dependency for the candidate: no token means a guest (None); a token must be valid."""
    scheme, _, token = authorization.partition(" ")
    if not SUPABASE_URL or scheme.lower() != "bearer" or not token:
        return None
    return _claims(token)


def require_hr(authorization: str = Header(default="")) -> dict:
    """FastAPI dependency (like a NestJS JwtAuthGuard + RolesGuard): 401 without a valid token, 403 unless the role is hr."""
    if not SUPABASE_URL:
        raise HTTPException(status_code=503, detail="HR-ის შესვლა არ არის დაყენებული (SUPABASE_URL .env-ში).")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="შედით HR-ის ანგარიშით.")
    claims = _claims(token)
    if (claims.get("app_metadata") or {}).get("role") != HR_ROLE:
        raise HTTPException(status_code=403, detail="ამ ანგარიშს HR-ის უფლება არ აქვს.")
    return claims
