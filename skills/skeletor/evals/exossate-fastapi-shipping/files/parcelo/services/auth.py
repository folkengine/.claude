import hashlib
import hmac
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select

from parcelo.config import get_settings
from parcelo.repositories.db import User, session_scope
from parcelo.schemas import TokenOut


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000).hex()


def login(email: str, password: str) -> TokenOut | None:
    settings = get_settings()
    with session_scope() as s:
        user = s.scalar(select(User).where(User.email == email.lower()))
        if user is None or user.disabled:
            return None
        salt, _, digest = user.password_hash.partition("$")
        if not hmac.compare_digest(hash_password(password, salt), digest):
            return None
        ttl = timedelta(minutes=settings.jwt_ttl_minutes)
        claims = {"sub": str(user.id), "exp": datetime.now(UTC) + ttl}
        return TokenOut(access_token=jwt.encode(claims, settings.jwt_secret, "HS256"), expires_in=int(ttl.total_seconds()))
