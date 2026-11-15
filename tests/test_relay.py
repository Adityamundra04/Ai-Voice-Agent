import asyncio

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app
from backend.pipeline import relay as relay_mod
from backend.pipeline.relay import RelayHub
from backend.pipeline.session import VoiceSession
from backend.pipeline.vad import EnergyVAD
from backend.routes.webhooks import twilio_signature
from backend.services.channels import RelayChannel
from tests.fakes import FakeLLM, FakeSTT, FakeTTS, chunks, silence, tone

SPEECH = np.concatenate([silence(0.3), tone(1.0), silence(1.0)])


class FakeChannel(RelayChannel):
    name = "fake"

    def __init__(self):
        self.sent: list[str] = []

    async def send(self, text, to=None):
        self.sent.append(text)
        return "SM123"


async def settle(hub):
    for _ in range(5):
        await asyncio.sleep(0.05)
        if hub._tasks:
            await asyncio.gather(*list(hub._tasks), return_exceptions=True)


async def make(llm=None):
    channel = FakeChannel()
    hub = RelayHub([channel])
    sent = []

    async def send(message):
        sent.append(message)

    session = VoiceSession(send, stt=FakeSTT("मैं रवि हूँ, मीटिंग के बारे में बात करनी है।"),
                           llm=llm or FakeLLM(["आदित्य जी कह रहे हैं कि पाँच बजे ठीक है।"]),
                           tts=FakeTTS(), vad=EnergyVAD(), phone_sim=False, relay=True, hub=hub)
    await session.start()
    await session.response_task
    await session.on_control({"type": "playback_done"})
    return session, hub, channel, sent


async def feed(session, audio):
    for frame in chunks(audio):
        await session.on_audio(frame)


async def test_caller_turn_goes_to_owner_and_reply_is_spoken():
    session, hub, channel, sent = await make()
    assert session.relay and session.state == "SCREENING"
    await feed(session, SPEECH)
    await session.response_task
    await settle(hub)
    assert "मैं रवि हूँ" in channel.sent[0] and "/end" in channel.sent[0]
    assert session.state == "WAITING_OWNER"
    types = [m["type"] for m in sent]
    assert "relay_sent" in types and "waiting_owner" in types

    await hub.handle_owner_message("Haan, 5 baje theek hai")
    await settle(hub)
    await session.response_task
    spoken = [m["text"] for m in sent if m["type"] == "agent_text"]
    assert spoken[-1] == "आदित्य जी कह रहे हैं कि पाँच बजे ठीक है।"
    assert any(m["type"] == "owner_message" for m in sent)
    assert session.state == "WAITING_CALLER" and session.timeout_task is None


async def test_no_reply_takes_a_message_and_ends(monkeypatch):
    monkeypatch.setattr(settings, "RELAY_TIMEOUT_SECS", 0.2)
    session, hub, channel, sent = await make()
    await feed(session, SPEECH)
    await session.response_task
    await asyncio.sleep(0.4)
    await settle(hub)
    assert session.ended and any(m["type"] == "call_ended" and m["reason"] == "timeout" for m in sent)
    assert any("message taken" in t for t in channel.sent)


async def test_owner_can_end_the_call():
    session, hub, channel, sent = await make()
    await feed(session, SPEECH)
    await session.response_task
    await hub.handle_owner_message("/end")
    await settle(hub)
    assert session.ended
    assert any(m["type"] == "call_ended" and m["reason"] == "owner_end" for m in sent)


@pytest.fixture
def twilio_env(monkeypatch):
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "test-token")
    monkeypatch.setattr(settings, "OWNER_WHATSAPP", "+919999999999")
    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "https://example.ngrok.app")
    received = []

    async def fake_handle(text, profile=None):
        received.append(text)

    monkeypatch.setattr(relay_mod.relay_hub, "handle_owner_message", fake_handle)
    return received


def post(client, params, token="test-token"):
    url = "https://example.ngrok.app/webhooks/twilio-whatsapp"
    sig = twilio_signature(token, url, params)
    return client.post("/webhooks/twilio-whatsapp", data=params, headers={"X-Twilio-Signature": sig})


def test_webhook_accepts_signed_owner_message(twilio_env):
    with TestClient(app) as client:
        r = post(client, {"From": "whatsapp:+919999999999", "Body": "Haan theek hai", "MessageSid": "SM1"})
    assert r.status_code == 200 and "<Response>" in r.text
    assert twilio_env == ["Haan theek hai"]


def test_webhook_rejects_bad_signature_and_strangers(twilio_env):
    with TestClient(app) as client:
        assert post(client, {"From": "whatsapp:+919999999999", "Body": "hi"}, token="wrong").status_code == 403
        assert post(client, {"From": "whatsapp:+911111111111", "Body": "hi"}).status_code == 200
    assert twilio_env == []
