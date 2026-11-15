"""
Relay channels: how caller turns reach the owner and how replies come back.

Each channel only *sends* to the owner. Replies arrive through a webhook route
(backend/routes/webhooks.py) and are handed to the relay hub.
Choose channels with RELAY_CHANNEL (comma list), e.g. "twilio_whatsapp" or "telegram,twilio_whatsapp".
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod

from backend.config import settings
from backend.services.llm import get_http_client

logger = logging.getLogger("ai_voice_agent.channels")


class RelayChannel(ABC):
    name = "channel"

    @abstractmethod
    async def send(self, text: str, to: str | None = None) -> str | None:
        """Send text to an owner (to = their WhatsApp number; None = the .env owner). Returns the message id."""


class TwilioWhatsAppChannel(RelayChannel):
    """WhatsApp through Twilio (Sandbox for the prototype, a registered sender later)."""

    name = "twilio_whatsapp"
    MIN_INTERVAL_SECS = 3.0  # the Sandbox allows one message every 3 seconds
    MAX_CHARS = 1500  # Twilio's limit is 1600

    def __init__(self):
        self.sid = settings.TWILIO_ACCOUNT_SID
        self.token = settings.TWILIO_AUTH_TOKEN
        self.sender = settings.TWILIO_WHATSAPP_FROM
        self.default_to = settings.OWNER_WHATSAPP
        self._lock = asyncio.Lock()
        self._last_sent = 0.0

    @staticmethod
    def configured() -> bool:
        return all([settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_WHATSAPP_FROM])

    async def send(self, text: str, to: str | None = None) -> str | None:
        number = to or self.default_to
        if not number:
            raise RuntimeError("No WhatsApp number for this owner")
        async with self._lock:  # keep order and respect the rate limit
            wait = self.MIN_INTERVAL_SECS - (time.monotonic() - self._last_sent)
            if wait > 0:
                await asyncio.sleep(wait)
            r = await get_http_client().post(
                f"https://api.twilio.com/2010-04-01/Accounts/{self.sid}/Messages.json",
                data={"From": self.sender, "To": f"whatsapp:{number}", "Body": text[: self.MAX_CHARS]},
                auth=(self.sid, self.token),
            )
            self._last_sent = time.monotonic()
        if r.status_code >= 300:
            raise RuntimeError(f"Twilio returned {r.status_code}: {r.text[:300]}")
        return r.json().get("sid")


def build_channels() -> list[RelayChannel]:
    channels: list[RelayChannel] = []
    for name in [n.strip() for n in settings.RELAY_CHANNEL.split(",") if n.strip()]:
        if name == "twilio_whatsapp":
            if TwilioWhatsAppChannel.configured():
                channels.append(TwilioWhatsAppChannel())
            else:
                logger.warning("RELAY_CHANNEL has twilio_whatsapp but TWILIO_ACCOUNT_SID / AUTH_TOKEN / WHATSAPP_FROM are not all set")
        else:
            logger.warning("Relay channel %r is not built yet; skipping", name)
    return channels


async def send_sms(to: str, text: str) -> str | None:
    """Plain SMS through Twilio (missed-call follow-up). Needs TWILIO_SMS_FROM."""
    if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_SMS_FROM):
        raise RuntimeError("SMS not configured: set TWILIO_SMS_FROM")
    r = await get_http_client().post(
        f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json",
        data={"From": settings.TWILIO_SMS_FROM, "To": to, "Body": text[:1500]},
        auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
    )
    if r.status_code >= 300:
        raise RuntimeError(f"Twilio SMS {r.status_code}: {r.text[:300]}")
    return r.json().get("sid")
