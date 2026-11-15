"""
Encryption for secrets stored in the database: Gmail app passwords and similar.
Fernet (AES-128-CBC + HMAC) with a key derived from ENCRYPTION_KEY (or SECRET_KEY if that is empty).
Changing the key makes stored secrets unreadable: the owner then reconnects the integration.
"""

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from backend.config import settings


def _fernet() -> Fernet:
    secret = settings.ENCRYPTION_KEY or settings.SECRET_KEY
    if not secret:
        raise RuntimeError("Set ENCRYPTION_KEY (or SECRET_KEY) in .env to store secrets")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))


def encrypt(data: dict) -> str:
    return _fernet().encrypt(json.dumps(data).encode()).decode()


def decrypt(token: str | None) -> dict:
    if not token:
        return {}
    try:
        return json.loads(_fernet().decrypt(token.encode()))
    except (InvalidToken, ValueError):
        return {}
