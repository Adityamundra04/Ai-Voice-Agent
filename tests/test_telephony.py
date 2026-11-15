"""Phone line bridge (Twilio / Exotel media streams) with a fake WebSocket and a fake session."""

import asyncio
import base64
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.config import settings
from backend.main import app
from backend.pipeline import audio as audio_mod
from backend.routes.telephony import stream_token
from backend.routes.webhooks import twilio_signature
from backend.services.telephony import PhoneBridge


class FakeWS:
    def __init__(self, incoming):
        self.incoming = [json.dumps(m) for m in incoming]
        self.sent, self.closed = [], False

    async def receive_text(self):
        await asyncio.sleep(0)
        if not self.incoming:
            raise WebSocketDisconnect()
        return self.incoming.pop(0)

    async def send_text(self, text):
        self.sent.append(json.loads(text))

    async def close(self, code=1000):
        self.closed = True


class FakeSession:
    def __init__(self, send, **kwargs):
        self.send, self.kwargs = send, kwargs
        self.audio, self.controls, self.started, self.closed = [], [], False, False

    async def start(self):
        self.started = True
        await self.send({"type": "audio", "data": base64.b64encode(b"mp3").decode()})

    async def on_audio(self, pcm):
        self.audio.append(pcm)

    async def on_control(self, msg):
        self.controls.append(msg)

    async def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def fake_decoder(monkeypatch):
    # 0.25 s of a quiet tone at 8 kHz instead of decoding a real MP3
    t = np.arange(2000) / 8000
    pcm = (3000 * np.sin(2 * np.pi * 300 * t)).astype("<i2").tobytes()
    monkeypatch.setattr(audio_mod, "decode_to_pcm16", lambda mp3, rate=8000: pcm)


def test_mulaw_roundtrip():
    x = (8000 * np.sin(np.linspace(0, 20, 800))).astype(np.int16)
    y = audio_mod.mulaw_decode(audio_mod.mulaw_encode(x))
    assert len(y) == len(x)
    assert np.max(np.abs(y.astype(int) - x.astype(int))) < 500


def _start(provider):
    if provider == "twilio":
        return {"event": "start", "streamSid": "MZ1",
                "start": {"callSid": "CA1", "customParameters": {"from": "+919876543210"}}}
    return {"event": "start", "stream_sid": "S1", "start": {"call_sid": "C1", "from": "09876543210"}}


async def _run(provider, extra):
    sessions = []

    def factory(send, **kw):
        sessions.append(FakeSession(send, **kw))
        return sessions[0]

    ws = FakeWS([_start(provider), *extra])
    bridge = PhoneBridge(ws, provider, session_factory=factory)
    await bridge.run()
    return ws, sessions[0]


async def test_twilio_stream():
    media = {"event": "media", "media": {"payload": base64.b64encode(b"\xff" * 160).decode()}}
    ws, s = await _run("twilio", [media, {"event": "mark", "mark": {"name": "m1"}}, {"event": "stop"}])
    assert s.started and s.closed
    assert s.kwargs["caller_number"] == "+919876543210" and s.kwargs["source"] == "twilio"
    assert len(s.audio) == 1 and len(s.audio[0]) == 320 * 2  # 20 ms at 16 kHz, 16-bit
    media_out = [m for m in ws.sent if m["event"] == "media"]
    assert media_out and all(m["streamSid"] == "MZ1" for m in media_out)
    assert sum(len(base64.b64decode(m["media"]["payload"])) for m in media_out) == 2000  # mu-law: 1 byte/sample
    assert ws.sent[-1] == {"event": "mark", "streamSid": "MZ1", "mark": {"name": "m1"}}
    assert {"type": "playback_done"} in s.controls


async def test_exotel_stream_pads_to_320():
    pcm = np.zeros(160, dtype="<i2").tobytes()
    media = {"event": "media", "media": {"payload": base64.b64encode(pcm).decode()}}
    ws, s = await _run("exotel", [media, {"event": "stop"}])
    assert s.kwargs["caller_number"] == "09876543210" and s.kwargs["transfer"] is None
    assert len(s.audio[0]) == 640
    for m in ws.sent:
        assert m["stream_sid"] == "S1"
        if m["event"] == "media":
            assert len(base64.b64decode(m["media"]["payload"])) % 320 == 0


async def test_interrupt_sends_clear_and_hangup_after_playback():
    ws = FakeWS([])
    bridge = PhoneBridge(ws, "twilio")
    bridge.stream_sid = "MZ1"
    bridge.session = FakeSession(bridge._from_session)
    await bridge._from_session({"type": "audio", "data": base64.b64encode(b"x").decode()})
    await bridge._from_session({"type": "interrupt"})
    assert ws.sent[-1] == {"event": "clear", "streamSid": "MZ1"}
    await bridge._from_session({"type": "audio", "data": base64.b64encode(b"x").decode()})
    await bridge._from_session({"type": "call_ended"})
    assert not ws.closed  # waits for the goodbye to finish playing
    await bridge._on_mark("m2")
    assert ws.closed


def test_stream_rejects_bad_token(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "s3cret")
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws/telephony/twilio/wrong") as ws:
        ws.receive_text()
    with pytest.raises(WebSocketDisconnect), client.websocket_connect(f"/ws/telephony/skype/{stream_token()}") as ws:
        ws.receive_text()


def test_twilio_incoming_twiml(monkeypatch):
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setattr(settings, "SECRET_KEY", "s3cret")
    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "https://example.ngrok.app")
    client = TestClient(app)
    params = {"From": "+919876543210", "CallSid": "CA1"}
    url = "https://example.ngrok.app/telephony/twilio/incoming"
    assert client.post("/telephony/twilio/incoming", data=params).status_code == 403
    r = client.post("/telephony/twilio/incoming", data=params,
                    headers={"X-Twilio-Signature": twilio_signature("tok", url, params)})
    assert r.status_code == 200
    assert f"wss://example.ngrok.app/ws/telephony/twilio/{stream_token()}" in r.text
    assert 'value="+919876543210"' in r.text
