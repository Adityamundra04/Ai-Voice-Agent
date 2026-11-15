"""
Phone line bridge: connects a provider's media stream to a VoiceSession.

Twilio Media Streams and Exotel Voicebot streams use almost the same JSON-over-WebSocket protocol:
  start  {streamSid|stream_sid, start: {callSid|call_sid, from, customParameters}}
  media  {media: {payload: base64 audio}}   inbound caller audio, ~20 ms per message
  mark   {mark: {name}}                      echoed back when our audio before it finished playing
  stop                                       call ended
Audio: Twilio = 8 kHz mu-law, Exotel = 8 kHz 16-bit PCM. The pipeline runs at 16 kHz.
We send: media (agent audio), mark (to learn when playback ends), clear (barge-in: stop playback).
"""

import asyncio
import base64
import contextlib
import json
import logging
from xml.sax.saxutils import escape

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect

from backend.accounts.limits import allow
from backend.accounts.resolve import profile_for_called_number
from backend.config import settings
from backend.pipeline import audio as audio_mod
from backend.pipeline.audio import SAMPLE_RATE, float_to_pcm16, resample
from backend.services.llm import get_http_client

logger = logging.getLogger("ai_voice_agent.telephony")

PROVIDERS = ("twilio", "exotel")


class PhoneBridge:
    def __init__(self, ws: WebSocket, provider: str, session_factory=None):
        assert provider in PROVIDERS
        self.ws, self.provider = ws, provider
        self.sid_key = "streamSid" if provider == "twilio" else "stream_sid"
        self.stream_sid: str | None = None
        self.call_sid: str | None = None
        self.session = None
        self._factory = session_factory
        self._lock = asyncio.Lock()
        self._marks: set[str] = set()
        self._mark_n = 0
        self._ending = False
        self._closed = False

    # ---------------- inbound ----------------
    async def run(self) -> None:
        try:
            while True:
                msg = json.loads(await self.ws.receive_text())
                event = msg.get("event")
                if event == "start":
                    await self._on_start(msg)
                elif event == "media" and self.session is not None:
                    await self.session.on_audio(self._to_pipeline(msg["media"]["payload"]))
                elif event == "mark":
                    await self._on_mark(msg.get("mark", {}).get("name", ""))
                elif event == "stop":
                    break
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            self._closed = True
            if self.session is not None:
                await self.session.close()

    async def _on_start(self, msg: dict) -> None:
        start = msg.get("start", {})
        self.stream_sid = msg.get(self.sid_key) or start.get("streamSid") or start.get("stream_sid")
        self.call_sid = start.get("callSid") or start.get("call_sid")
        params = start.get("customParameters") or start.get("custom_parameters") or {}
        caller = params.get("from") or start.get("from")
        called = params.get("to") or start.get("to")
        transfer = self._twilio_transfer if self.provider == "twilio" and settings.TWILIO_ACCOUNT_SID else None
        profile = await profile_for_called_number(called)  # whose agent number was called
        if caller and not allow(f"call:{profile.user_id}:{caller}", settings.CALLER_RATE_LIMIT, 600):
            logger.warning("Rate limit: too many calls from %s; hanging up", caller)
            await self._hangup()
            return
        factory = self._factory or _default_session
        self.session = factory(self._from_session, source=self.provider, caller_number=caller, transfer=transfer,
                               profile=profile)
        logger.info("Phone call %s from %s to %s via %s", self.call_sid, caller, called, self.provider)
        await self.session.start()

    def _to_pipeline(self, payload: str) -> bytes:
        raw = base64.b64decode(payload)
        pcm8 = audio_mod.mulaw_decode(raw) if self.provider == "twilio" else np.frombuffer(raw, dtype="<i2")
        return float_to_pcm16(resample(pcm8.astype(np.float32) / 32768.0, 8000, SAMPLE_RATE))

    async def _on_mark(self, name: str) -> None:
        self._marks.discard(name)
        if not self._marks and self.session is not None:
            await self.session.on_control({"type": "playback_done"})
            if self._ending:
                await self._hangup()

    # ---------------- outbound ----------------
    async def _from_session(self, message: dict) -> None:
        kind = message.get("type")
        if kind == "audio":
            await self._play(base64.b64decode(message["data"]))
        elif kind == "interrupt":
            self._marks.clear()
            await self._send({"event": "clear", self.sid_key: self.stream_sid})
        elif kind == "call_ended":
            self._ending = True
            if not self._marks:
                await self._hangup()

    async def _play(self, mp3: bytes) -> None:
        pcm8 = audio_mod.decode_to_pcm16(mp3, 8000)
        if self.provider == "twilio":
            data, chunk = audio_mod.mulaw_encode(np.frombuffer(pcm8, dtype="<i2")), 160 * 5  # 100 ms
        else:
            data, chunk = pcm8, 3200  # 100 ms of 16-bit 8 kHz (Exotel wants multiples of 320 bytes)
        for i in range(0, len(data), chunk):
            piece = data[i: i + chunk]
            if self.provider == "exotel" and len(piece) % 320:
                piece += b"\x00" * (320 - len(piece) % 320)
            await self._send({"event": "media", self.sid_key: self.stream_sid,
                              "media": {"payload": base64.b64encode(piece).decode()}})
        self._mark_n += 1
        name = f"m{self._mark_n}"
        self._marks.add(name)
        await self._send({"event": "mark", self.sid_key: self.stream_sid, "mark": {"name": name}})

    async def _send(self, obj: dict) -> None:
        if self._closed:
            return
        async with self._lock:
            with contextlib.suppress(Exception):
                await self.ws.send_text(json.dumps(obj))

    async def _hangup(self) -> None:
        await asyncio.sleep(0.3)
        self._closed = True
        with contextlib.suppress(Exception):
            await self.ws.close()

    async def _twilio_transfer(self, number: str) -> bool:
        """Redirect the live call to <Dial number>; the media stream then ends."""
        if not self.call_sid:
            return False
        twiml = f"<Response><Dial>{escape(number)}</Dial></Response>"
        r = await get_http_client().post(
            f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Calls/{self.call_sid}.json",
            data={"Twiml": twiml}, auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN))
        if r.status_code >= 300:
            raise RuntimeError(f"Twilio {r.status_code}: {r.text[:200]}")
        return True


def _default_session(send, **kwargs):
    from backend.pipeline.session import VoiceSession

    return VoiceSession(send, phone_sim=False, **kwargs)
