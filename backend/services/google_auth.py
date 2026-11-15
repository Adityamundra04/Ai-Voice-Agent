"""
Google service-account sign-in (no OAuth screen, nothing expires).
Used by Google Calendar and Google Text-to-Speech.
"""

import base64
import json
import logging
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from backend.config import BASE_DIR
from backend.services.llm import get_http_client

logger = logging.getLogger("ai_voice_agent.google_auth")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def signed_jwt(sa: dict, scope: str, issued_at: int | None = None) -> str:
    """Service-account assertion (RS256), exchanged for an access token."""
    iat = issued_at or int(time.time())
    header = {"alg": "RS256", "typ": "JWT", "kid": sa.get("private_key_id", "")}
    claims = {"iss": sa["client_email"], "scope": scope, "aud": sa["token_uri"], "iat": iat, "exp": iat + 3600}
    unsigned = f"{_b64(json.dumps(header).encode())}.{_b64(json.dumps(claims).encode())}"
    key = serialization.load_pem_private_key(sa["private_key"].encode(), password=None)
    signature = key.sign(unsigned.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{unsigned}.{_b64(signature)}"


def load_service_account(path_str: str) -> dict | None:
    if not path_str:
        return None
    path = Path(path_str)
    path = path if path.is_absolute() else BASE_DIR / path
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))  # utf-8-sig: Notepad may add a BOM
    except Exception as exc:
        logger.warning("Cannot read Google service account file %s (%s)", path.name, exc)
        return None


class ServiceAccountAuth:
    def __init__(self, sa: dict, scope: str):
        self.sa, self.scope = sa, scope
        self._token: str | None = None
        self._expires = 0.0

    @property
    def email(self) -> str:
        return self.sa.get("client_email", "")

    async def token(self) -> str:
        if self._token and time.time() < self._expires - 60:
            return self._token
        r = await get_http_client().post(self.sa["token_uri"], data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": signed_jwt(self.sa, self.scope)})
        if r.status_code != 200:
            raise RuntimeError(f"Google sign-in failed ({r.status_code}): {r.text[:200]}")
        data = r.json()
        self._token, self._expires = data["access_token"], time.time() + data.get("expires_in", 3600)
        return self._token
