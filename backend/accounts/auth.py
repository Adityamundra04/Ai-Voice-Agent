"""
Simplified auth module - no login required.
Provides a default account for development/testing without authentication.
"""

import base64
import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass

from fastapi import Header, HTTPException

from backend.config import settings
from backend.db.recorder import recorder

logger = logging.getLogger("ai_voice_agent.auth")

ROLES = {"owner": 3, "admin": 2, "staff": 1}


@dataclass
class Account:
    user_id: str
    role: str
    email: str | None = None

    def at_least(self, role: str) -> bool:
        return ROLES.get(self.role, 0) >= ROLES[role]


# ---------------- tokens ----------------
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(settings.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).digest())


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_token(user_id: str, role: str, email: str | None, days: int | None = None) -> str:
    if not settings.SECRET_KEY:
        raise RuntimeError("SECRET_KEY is required for logins")
    exp = int(time.time() + 86400 * (days or settings.AUTH_TOKEN_DAYS))
    payload = _b64(json.dumps({"uid": user_id, "role": role, "email": email, "exp": exp}).encode())
    return f"{payload}.{_sign(payload)}"


def _sign(payload: str) -> str:
    return _b64(hmac.new(settings.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).digest())


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def read_token(token: str) -> Account | None:
    try:
        payload, sig = token.split(".", 1)
        if not settings.SECRET_KEY or not hmac.compare_digest(sig, _sign(payload)):
            return None
        data = json.loads(_unb64(payload))
        if data["exp"] < time.time() or data["role"] not in ROLES:
            return None
        return Account(user_id=data["uid"], role=data["role"], email=data.get("email"))
    except Exception:
        return None


def _default_account() -> Account:
    if not recorder.user_id:
        raise HTTPException(503, "Database not connected: run `docker compose up -d db` and `alembic upgrade head`, then restart.")
    return Account(user_id=recorder.user_id, role="owner", email=settings.OWNER_EMAIL or settings.GMAIL_ADDRESS or None)


async def current_account(authorization: str = Header(default="")) -> Account:
    """Return a default account without requiring authentication."""
    return _default_account()


def require(role: str):
    async def check(authorization: str = Header(default="")) -> Account:
        account = await current_account(authorization)
        if not account.at_least(role):
            raise HTTPException(403, f"Needs {role} access")
        return account

    return check