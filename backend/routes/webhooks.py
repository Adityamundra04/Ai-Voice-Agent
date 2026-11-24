"""
Relay webhooks: the owner's replies come in here.

POST /webhooks/twilio-whatsapp
    Set as "When a message comes in" in Twilio -> Messaging -> Try it out ->
    Send a WhatsApp message -> Sandbox settings:  https://<PUBLIC_BASE_URL>/webhooks/twilio-whatsapp
    Every request must carry a valid X-Twilio-Signature (HMAC-SHA1 with TWILIO_AUTH_TOKEN),
    and only messages from OWNER_WHATSAPP are passed on to calls.
"""

import base64
import hashlib
import hmac
import logging

from fastapi import APIRouter, Request, Response

from backend.accounts.resolve import profile_for_whatsapp
from backend.config import settings
from backend.pipeline.relay import relay_hub

logger = logging.getLogger("ai_voice_agent.webhooks")
router = APIRouter(prefix="/webhooks")

EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'


def twilio_signature(auth_token: str, url: str, params: dict[str, str]) -> str:
    """Twilio's scheme: full URL + every POST param (sorted by name) as name+value, HMAC-SHA1, base64."""
    data = url + "".join(name + params[name] for name in sorted(params))
    digest = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def public_url(request: Request) -> str:
    """The URL Twilio called. Behind ngrok/Caddy the server sees localhost, so use PUBLIC_BASE_URL."""
    if not settings.PUBLIC_BASE_URL:
        return str(request.url)
    query = f"?{request.url.query}" if request.url.query else ""
    return settings.PUBLIC_BASE_URL.rstrip("/") + request.url.path + query


@router.post("/twilio-whatsapp")
async def twilio_whatsapp(request: Request):
    form = await request.form()
    params = {key: str(value) for key, value in form.items()}
    
    # DIAGNOSTIC: Log incoming webhook
    logger.info(
        "[WHATSAPP INBOUND] MessageSid=%s From=%s To=%s Body=%s",
        params.get("MessageSid"),
        params.get("From"),
        params.get("To"),
        params.get("Body", "")[:100],
    )
    
    signature = request.headers.get("X-Twilio-Signature", "")
    expected = twilio_signature(settings.TWILIO_AUTH_TOKEN, public_url(request), params) if settings.TWILIO_AUTH_TOKEN else ""
    if not expected or not hmac.compare_digest(expected, signature):
        logger.warning("Rejected Twilio webhook: bad signature (check PUBLIC_BASE_URL matches the URL set in Twilio)")
        return Response(status_code=403)

    # only registered owners can talk to callers: the .env owner or an account's WhatsApp number
    profile = await profile_for_whatsapp(params.get("From", ""))
    if profile is None:
        logger.warning("Ignored WhatsApp message from a number that belongs to no account")
        return Response(EMPTY_TWIML, media_type="text/xml")

    body = params.get("Body", "")
    logger.info(
        "[WHATSAPP INBOUND] Processing message: profile=%s, body=%s",
        profile.user_id if profile else "unknown",
        body[:100],
    )
    
    await relay_hub.handle_owner_message(body, None if profile.is_default else profile)
    return Response(EMPTY_TWIML, media_type="text/xml")
