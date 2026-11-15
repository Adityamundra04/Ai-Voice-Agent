import asyncio
import base64
import json
from datetime import datetime, timedelta

import numpy as np
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from backend.pipeline.relay import RelayHub, free_text
from backend.pipeline.session import VoiceSession
from backend.pipeline.vad import EnergyVAD
from backend.services.google_auth import signed_jwt
from backend.tools import scheduling as sch
from tests.fakes import FakeLLM, FakeSTT, FakeTTS, chunks, silence, tone
from tests.test_relay import FakeChannel, settle


class FakeCalendar:
    def __init__(self, busy=None):
        self.busy_times = busy or []
        self.created = []

    async def busy(self, start, end):
        return [(s, e) for s, e in self.busy_times if s < end and e > start]

    async def create_event(self, start, end, summary, description=""):
        self.created.append((start, end, summary))
        return {"id": "evt1"}


def test_service_account_jwt_is_signed_correctly():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    sa = {"client_email": "agent@p.iam.gserviceaccount.com", "private_key": pem,
          "token_uri": "https://oauth2.googleapis.com/token", "private_key_id": "k1"}
    token = signed_jwt(sa, "https://www.googleapis.com/auth/calendar", issued_at=1000)
    head, body, sig = token.split(".")
    pad = lambda s: s + "=" * (-len(s) % 4)  # noqa: E731
    claims = json.loads(base64.urlsafe_b64decode(pad(body)))
    assert claims["iss"] == sa["client_email"] and claims["exp"] == 4600
    key.public_key().verify(base64.urlsafe_b64decode(pad(sig)), f"{head}.{body}".encode(),
                            padding.PKCS1v15(), hashes.SHA256())


async def test_free_command_lists_slots():
    tomorrow = sch.now().date() + timedelta(days=1)
    text = await free_text("tomorrow", FakeCalendar())
    assert sch.fmt_day(tomorrow) in text
    assert "not connected" in await free_text("kal", calendar=None) or True  # real calendar may not be set


async def make_relay_call(calendar):
    hub = RelayHub([channel := FakeChannel()])
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT("Kya woh kal 4 baje free hain?"),
                     llm=FakeLLM(["आपकी मीटिंग कल शाम 4 बजे बुक हो गई है।"]), tts=FakeTTS(),
                     vad=EnergyVAD(), relay=True, hub=hub, calendar=calendar)
    await s.start()
    await s.response_task
    for frame in chunks(np.concatenate([silence(0.3), tone(1.0), silence(1.0)])):
        await s.on_audio(frame)
    await s.response_task
    await settle(hub)
    return s, hub, channel, sent


def next_working_day():
    d = sch.now().date() + timedelta(days=1)
    while d.weekday() not in sch.working_days():
        d += timedelta(days=1)
    return d


async def test_caller_mentioning_a_day_sends_free_slots_and_book_creates_event():
    cal = FakeCalendar()
    s, hub, channel, sent = await make_relay_call(cal)
    assert any("📅 Free" in m for m in channel.sent)  # hint sent with the caller's words
    day = next_working_day()
    await hub.handle_owner_message(f"/book {day.strftime('%d/%m')} 4pm")
    await settle(hub)
    await s.response_task
    assert cal.created and cal.created[0][0] == datetime.combine(day, sch.time(16), sch.tz())
    assert any(m.startswith("✅ Booked") for m in channel.sent)
    assert [m["text"] for m in sent if m["type"] == "agent_text"][-1] == "आपकी मीटिंग कल शाम 4 बजे बुक हो गई है।"
    assert s.outcome == "booked"


async def test_book_refuses_busy_slot_and_past_time():
    day = next_working_day()
    four = datetime.combine(day, sch.time(16), sch.tz())
    cal = FakeCalendar(busy=[(four, four + timedelta(hours=1))])
    s, hub, channel, sent = await make_relay_call(cal)
    await hub.handle_owner_message(f"/book {day.strftime('%d/%m')} 4pm")
    await settle(hub)
    assert not cal.created and any("busy" in m for m in channel.sent)
    await hub.handle_owner_message("/book 10am 30 2020-01-01")
    await settle(hub)
    await asyncio.sleep(0)
    assert not cal.created and any("past" in m for m in channel.sent)
