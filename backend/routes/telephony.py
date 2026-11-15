"""
Phone routes.

  POST /telephony/twilio/incoming        Twilio number -> "A call comes in" webhook (signed). Returns TwiML
                                          that connects the call to our media stream.
  WS   /ws/telephony/{provider}/{token}  media stream (provider = twilio | exotel). The token keeps strangers
                                          out; get the full URLs with:  python -m backend.tools.phone_urls
"""

import hashlib
import hmac
import logging
from xml.sax.saxutils import escape, quoteattr

from fastapi import APIRouter, Request, Response, WebSocket

from backend.config import settings
from backend.routes.webhooks import public_url, twilio_signature
from backend.services.telephony import PROVIDERS, PhoneBridge

logger = logging.getLogger("ai_voice_agent.telephony")
router = APIRouter()


def stream_token() -> str:
    return hmac.new(settings.SECRET_KEY.encode(), b"telephony-stream", hashlib.sha256).hexdigest()[:32]


def stream_url(provider: str) -> str:
    base = settings.PUBLIC_BASE_URL.rstrip("/").replace("https://", "wss://").replace("http://", "ws://")
    return f"{base}/ws/telephony/{provider}/{stream_token()}"


@router.post("/telephony/twilio/incoming")
async def twilio_incoming(request: Request):
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    expected = twilio_signature(settings.TWILIO_AUTH_TOKEN, public_url(request), params) if settings.TWILIO_AUTH_TOKEN else ""
    if not expected or not hmac.compare_digest(expected, request.headers.get("X-Twilio-Signature", "")):
        return Response(status_code=403)
    caller, called = params.get("From", ""), params.get("To", "")
    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?><Response><Connect>'
        f"<Stream url={quoteattr(stream_url('twilio'))}>"
        f"<Parameter name=\"from\" value={quoteattr(caller)}/><Parameter name=\"to\" value={quoteattr(called)}/>"
        "</Stream></Connect></Response>"
    )
    return Response(twiml, media_type="text/xml")


@router.websocket("/ws/telephony/{provider}/{token}")
async def phone_stream(ws: WebSocket, provider: str, token: str):
    if provider not in PROVIDERS or not settings.SECRET_KEY or not hmac.compare_digest(token, stream_token()):
        await ws.close(code=1008)
        logger.warning("Rejected phone stream (bad provider or token)")
        return
    await ws.accept()
    await PhoneBridge(ws, provider).run()


__all__ = ["router", "stream_url", "escape"]
