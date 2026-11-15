"""Contacts/VIP/blocked, owner commands, Gmail context, spam warning, transfer, time limit, TTS fallback."""

import asyncio

import numpy as np
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.config import settings
from backend.db import recorder as recorder_mod
from backend.db.base import Base
from backend.db.recorder import CallRecorder
from backend.pipeline import commands
from backend.pipeline.relay import RelayHub
from backend.pipeline.session import VoiceSession
from backend.pipeline.understanding import extract_email, extract_name, normalize_phone
from backend.pipeline.vad import EnergyVAD
from backend.services.tts import TTSProvider
from backend.tools import contacts
from tests.fakes import FakeLLM, FakeSTT, FakeTTS, chunks, silence, tone
from tests.test_relay import FakeChannel, settle

SPEECH = np.concatenate([silence(0.3), tone(1.0), silence(1.0)])


@pytest.fixture
async def live_db(tmp_path, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'f.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    rec = CallRecorder()
    await rec.start(async_sessionmaker(engine, expire_on_commit=False))
    # contacts use the global recorder
    monkeypatch.setattr(recorder_mod.recorder, "enabled", True)
    monkeypatch.setattr(recorder_mod.recorder, "_sessionmaker", rec.sessionmaker)
    monkeypatch.setattr(recorder_mod.recorder, "user_id", rec.user_id)
    yield rec
    await rec.stop()
    await engine.dispose()


class FakeGmail:
    def __init__(self):
        self.searches, self.sent = [], []

    async def search(self, terms, days=30, limit=3):
        self.searches.append(terms)
        return [{"from": "Ravi <ravi@x.com>", "subject": "Project invoice", "date": "05 Oct"}]

    async def send(self, to, subject, body):
        self.sent.append((to, subject))


async def call(stt_text="Hello, main Ravi bol raha hoon", llm=None, caller=None, gmail=None, transfer=None, rec=None):
    hub = RelayHub([channel := FakeChannel()])
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT(stt_text), llm=llm or FakeLLM(["OK"]), tts=FakeTTS(), vad=EnergyVAD(),
                     relay=True, hub=hub, caller_number=caller, gmail=gmail, transfer=transfer,
                     recorder=rec or CallRecorder())
    await s.start()
    if s.response_task:
        await s.response_task
    return s, hub, channel, sent


async def speak(s, hub):
    for frame in chunks(SPEECH):
        await s.on_audio(frame)
    if s.response_task:
        await s.response_task
    await settle(hub)


def test_understanding_helpers():
    assert extract_name("Hello, main Ravi Kumar bol raha hoon") == "Ravi Kumar"
    assert extract_name("मैं रवि बोल रहा हूँ") == "रवि"
    assert extract_name("This is Priya from HDFC bank") == "Priya"
    assert extract_name("I am calling about the meeting") is None
    assert extract_email("send to ravi.k@example.co.in please") == "ravi.k@example.co.in"
    assert normalize_phone("098765 43210") == "+919876543210" and normalize_phone("whatsapp:+919876543210") == "+919876543210"


async def test_vip_is_greeted_by_name_and_owner_alerted(live_db):
    await contacts.upsert("9876543210", name="Ravi", vip=True)
    s, hub, channel, sent = await call(caller="+919876543210", rec=live_db)
    await settle(hub)
    assert "Ravi" in [m["text"] for m in sent if m["type"] == "agent_text"][0]
    assert any("VIP Ravi" in m for m in channel.sent)
    await speak(s, hub)
    assert "from Ravi (+919876543210)" in channel.sent[-1] or any("from Ravi" in m for m in channel.sent)


async def test_blocked_caller_is_ended_politely(live_db):
    await contacts.upsert("9123456789", blocked=True)
    s, hub, channel, sent = await call(caller="9123456789", rec=live_db)
    await settle(hub)
    assert s.ended and s.outcome == "blocked"
    assert any(m["type"] == "call_ended" for m in sent) and any("Blocked" in m for m in channel.sent)


async def test_owner_commands_manage_contacts(live_db):
    assert "VIP" in await commands.handle("/vip 98765 43210 Ravi Kumar")
    assert "blocked" in await commands.handle("/block 9111111111")
    listing = await commands.handle("/contacts")
    assert "Ravi Kumar" in listing and "+919111111111" in listing
    assert "unblocked" in await commands.handle("/unblock 9111111111")
    assert "Usage" in await commands.handle("/vip")
    assert "/book" in await commands.handle("/help")


async def test_commands_without_database_explain_why():
    assert "Database not connected" in await commands.handle("/contacts")
    assert "Gmail not connected" in await commands.handle("/mail ravi")


async def test_first_turn_sends_email_context_and_spam_warning():
    gmail = FakeGmail()
    s, hub, channel, sent = await call("Sir, this is Priya from XYZ bank with a credit card offer", gmail=gmail,
                                       llm=FakeLLM(["SPAM"]))
    await speak(s, hub)
    await settle(hub)
    assert gmail.searches and gmail.searches[0][0] == "Priya"
    assert any("📧" in m and "Project invoice" in m for m in channel.sent)
    assert any("looks like a sales/spam call" in m for m in channel.sent)


async def test_transfer_on_phone_calls():
    transferred = []

    async def transfer(number):
        transferred.append(number)
        return True

    settings_phone = settings.OWNER_PHONE
    s, hub, channel, sent = await call(transfer=transfer)
    await speak(s, hub)
    await hub.handle_owner_message("/transfer")
    await settle(hub)
    if settings_phone:
        assert transferred == [settings.OWNER_PHONE] and s.outcome == "transferred"
    else:
        assert any("phone number" in m for m in channel.sent)


async def test_book_with_email_sends_confirmation():
    from tests.test_calendar import FakeCalendar, next_working_day

    gmail, cal = FakeGmail(), FakeCalendar()
    hub = RelayHub([FakeChannel()])

    async def send(m):
        pass

    s = VoiceSession(send, stt=FakeSTT("main Ravi bol raha hoon"), llm=FakeLLM(["ठीक है।"]), tts=FakeTTS(),
                     vad=EnergyVAD(), relay=True, hub=hub, calendar=cal, gmail=gmail, recorder=CallRecorder())
    await s.start()
    await s.response_task
    await speak(s, hub)
    day = next_working_day()
    await hub.handle_owner_message(f"/book {day.strftime('%d/%m')} 4pm ravi@example.com")
    await settle(hub)
    await settle(hub)
    assert cal.created and cal.created[0][2] == "Call with Ravi"
    assert gmail.sent and gmail.sent[0][0] == "ravi@example.com"


async def test_call_time_limit(monkeypatch):
    monkeypatch.setattr(settings, "MAX_CALL_SECS", 0.3)
    s, hub, channel, sent = await call()
    await asyncio.sleep(0.6)
    await settle(hub)
    assert s.ended and s.outcome == "max_duration"


class BrokenTTS(TTSProvider):
    async def synthesize(self, text, voice=None):
        raise RuntimeError("voice service down")


async def test_tts_falls_back_to_edge(monkeypatch):
    import backend.pipeline.session as session_mod

    class FakeEdge(FakeTTS):
        pass

    monkeypatch.setattr(session_mod, "EdgeTTSProvider", FakeEdge)
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT("hello there friend"), llm=FakeLLM(["Fine, thanks. "]), tts=BrokenTTS(),
                     vad=EnergyVAD(), relay=False, recorder=CallRecorder())
    await s.start()
    await s.response_task
    for frame in chunks(SPEECH):
        await s.on_audio(frame)
    await s.response_task
    assert [m["text"] for m in sent if m["type"] == "agent_text"][-1] == "Fine, thanks."


async def test_edge_rejected_switches_to_backup_and_never_hangs(monkeypatch):
    import backend.pipeline.session as session_mod
    from backend.services import tts as tts_mod

    class RejectedEdge(tts_mod.EdgeTTSProvider):
        async def synthesize(self, text, voice=None):
            raise RuntimeError("WSServerHandshakeError: 403")

    class Backup(FakeTTS):
        pass

    monkeypatch.setattr(session_mod, "EdgeTTSProvider", tts_mod.EdgeTTSProvider)
    monkeypatch.setattr(session_mod, "backup_providers", lambda primary: [Backup()])
    monkeypatch.setattr(tts_mod, "_edge_down_until", 0.0)
    tts_mod._phrase_cache.clear()  # other tests may have cached the greeting already
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT("hello"), llm=FakeLLM(["Fine. "]), tts=RejectedEdge(), vad=EnergyVAD(),
                     relay=False, recorder=CallRecorder())
    await s.start()
    await s.response_task
    assert any(m["type"] == "audio" for m in sent) and isinstance(s.tts, Backup)  # switched for the rest of the call
    assert tts_mod.edge_down()

    # no backup at all: the text is shown with an error instead of hanging
    monkeypatch.setattr(session_mod, "backup_providers", lambda primary: [])
    tts_mod._phrase_cache.clear()  # the greeting was cached from the backup voice above
    sent.clear()
    s2 = VoiceSession(send, stt=FakeSTT("hello"), llm=FakeLLM(["Fine. "]), tts=RejectedEdge(), vad=EnergyVAD(),
                      relay=False, recorder=CallRecorder())
    await s2.start()
    await s2.response_task
    assert [m["type"] for m in sent][-2:] == ["agent_text", "error"]


def test_google_voice_names():
    from backend.services.tts import google_voice_for_text

    assert google_voice_for_text("नमस्ते").startswith("hi-IN")
    assert google_voice_for_text("Hello").startswith("en-IN")
