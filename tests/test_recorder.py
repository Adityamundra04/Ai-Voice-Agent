import asyncio

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.config import settings
from backend.db import models
from backend.db.base import Base, get_session
from backend.db.recorder import CallRecorder
from backend.main import app
from backend.pipeline.relay import RelayHub
from backend.pipeline.session import VoiceSession
from backend.pipeline.vad import EnergyVAD
from tests.fakes import FakeLLM, FakeSTT, FakeTTS, chunks, silence, tone
from tests.test_relay import FakeChannel, settle

SPEECH = np.concatenate([silence(0.3), tone(1.0), silence(1.0)])


@pytest.fixture
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    rec = CallRecorder()
    await rec.start(maker)
    yield rec, maker
    await rec.stop()
    await engine.dispose()


async def run_call(rec, relay=False, hub=None, owner_reply=None):
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT("Hello, is Aditya free today?"), llm=FakeLLM(["I will check with him right away. "]),
                     tts=FakeTTS(), vad=EnergyVAD(), phone_sim=False, relay=relay, hub=hub, recorder=rec)
    await s.start()
    await s.response_task
    await s.on_control({"type": "playback_done"})
    for frame in chunks(SPEECH):
        await s.on_audio(frame)
    await s.response_task
    if owner_reply:
        await hub.handle_owner_message(owner_reply)
        await settle(hub)
        await s.response_task
    await s.close()
    await rec.flush()
    return s


async def count(maker, model):
    async with maker() as db:
        return (await db.execute(select(func.count()).select_from(model))).scalar()


async def test_assistant_call_is_saved(db):
    rec, maker = db
    assert rec.enabled and rec.user_id
    s = await run_call(rec)
    async with maker() as dbs:
        call = await dbs.get(models.Call, s.db_id)
        speakers = (await dbs.execute(select(models.CallTurn.speaker).order_by(models.CallTurn.id))).scalars().all()
        cost = await dbs.get(models.CallCost, s.db_id)
        metrics = await dbs.get(models.CallMetrics, s.db_id)
    assert call.ended_at is not None and call.outcome == "answered"
    assert call.purpose == "Hello, is Aditya free today?"
    assert speakers == ["agent", "caller", "agent"]  # greeting, caller, reply
    assert cost.total_inr >= 0 and cost.asr_seconds > 0 and cost.telephony_minutes == 0
    assert "stt" in metrics.stages


async def test_relay_call_saves_whatsapp_messages(db):
    rec, maker = db
    hub = RelayHub([FakeChannel()])
    s = await run_call(rec, relay=True, hub=hub, owner_reply="Haan, 5 baje")
    async with maker() as dbs:
        call = await dbs.get(models.Call, s.db_id)
        relay = (await dbs.execute(select(models.RelayMessage.direction).order_by(models.RelayMessage.id))).scalars().all()
        owner = (await dbs.execute(select(models.CallTurn).where(models.CallTurn.speaker == "owner"))).scalars().all()
    assert call.outcome == "relayed"
    assert relay[0] == "out" and "in" in relay and relay[-1] == "out"  # caller turn, your reply, call ended
    assert owner[0].text == "Haan, 5 baje"


async def test_timeout_saves_message_taken(db, monkeypatch):
    monkeypatch.setattr(settings, "RELAY_TIMEOUT_SECS", 0.2)
    rec, maker = db
    hub = RelayHub([FakeChannel()])
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT("Call me back please"), llm=FakeLLM(["x"]), tts=FakeTTS(),
                     vad=EnergyVAD(), relay=True, hub=hub, recorder=rec)
    await s.start()
    await s.response_task
    for frame in chunks(SPEECH):
        await s.on_audio(frame)
    await s.response_task
    await asyncio.sleep(0.4)
    await settle(hub)
    await s.close()
    await rec.flush()
    async with maker() as dbs:
        call = await dbs.get(models.Call, s.db_id)
        taken = (await dbs.execute(select(models.MessageTaken))).scalars().all()
    assert call.outcome == "message" and taken[0].message == "Call me back please"


async def test_database_down_does_not_break_calls():
    rec = CallRecorder()
    await rec.start(async_sessionmaker(create_async_engine("sqlite+aiosqlite:////nonexistent/dir/x.db")))
    assert rec.enabled is False
    s = await run_call(rec)  # works, just not saved
    assert s.turns == 1


async def test_calls_api_lists_and_shows_calls(db, monkeypatch):
    rec, maker = db
    s = await run_call(rec)
    from backend.db import recorder as recorder_mod

    monkeypatch.setattr(recorder_mod.recorder, "user_id", rec.user_id)

    async def override():
        async with maker() as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        with TestClient(app) as client:
            listing = client.get("/api/calls").json()
            detail = client.get(f"/api/calls/{s.db_id}").json()
            missing = client.get("/api/calls/nope")
    finally:
        app.dependency_overrides.clear()
    assert listing[0]["id"] == s.db_id and listing[0]["turns"] == 3
    assert [t["speaker"] for t in detail["transcript"]] == ["agent", "caller", "agent"]
    assert detail["cost"]["total_inr"] >= 0 and missing.status_code == 404


def test_column_lengths_fit_real_values():
    """SQLite ignores VARCHAR lengths, PostgreSQL does not: guard the values we actually write."""
    from backend.db.models import AuditLog, RelayMessage
    from backend.services.channels import TwilioWhatsAppChannel

    assert len(TwilioWhatsAppChannel.name + ",telegram,sms") <= RelayMessage.__table__.c.channel.type.length
    assert AuditLog.__table__.c.actor.type.length >= 255


def test_latest_migration_is_known():
    from backend.tools.check_setup import latest_migration

    assert latest_migration() == "0003"
