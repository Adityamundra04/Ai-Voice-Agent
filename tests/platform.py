"""Shared helpers for multi-user tests: a real (SQLite) database behind the global recorder."""

import httpx
import numpy as np
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.accounts import limits, profile
from backend.accounts.auth import make_token
from backend.config import settings
from backend.db import recorder as recorder_mod
from backend.db.base import Base, get_session
from backend.db.models import AgentProfile, User
from backend.main import app
from backend.services.llm import LLMProvider
from tests.fakes import chunks, silence, tone

SPEECH = np.concatenate([silence(0.3), tone(1.0), silence(1.0)])


class ScriptedLLM(LLMProvider):
    """Returns the next scripted reply on each call (stream or generate)."""

    def __init__(self, replies: list[str]):
        self.replies, self.seen = list(replies), []

    def _next(self) -> str:
        return self.replies.pop(0) if self.replies else "ठीक है।"

    async def generate(self, messages):
        self.seen.append(messages)
        return self._next()

    async def stream(self, messages):
        self.seen.append(messages)
        text = self._next()
        for i in range(0, len(text), 7):
            yield text[i: i + 7]


@pytest.fixture
async def platform(tmp_path, monkeypatch):
    """Global recorder on a fresh SQLite DB; returns the sessionmaker. The .env owner is created."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'p.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    rec = recorder_mod.CallRecorder()
    await rec.start(maker)
    monkeypatch.setattr(recorder_mod, "recorder", rec, raising=True)
    for mod in ("backend.accounts.auth", "backend.accounts.profile", "backend.accounts.resolve",
                "backend.accounts.retention", "backend.routes.auth", "backend.routes.account",
                "backend.routes.settings_api", "backend.routes.integrations", "backend.routes.business",
                "backend.business.slots", "backend.business.kb", "backend.tools.contacts",
                "backend.pipeline.session"):
        import importlib

        m = importlib.import_module(mod)
        for name in ("recorder", "default_recorder"):
            if hasattr(m, name):
                monkeypatch.setattr(m, name, rec)
    monkeypatch.setattr(recorder_mod.recorder, "start", rec.start)
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret")
    monkeypatch.setattr(settings, "DASHBOARD_PASSWORD", "")
    monkeypatch.setattr(settings, "APP_ENV", "development")

    async def session():
        async with maker() as db:
            yield db

    app.dependency_overrides[get_session] = session
    profile.invalidate()
    limits.reset()
    yield rec
    app.dependency_overrides.clear()
    profile.invalidate()
    await rec.stop()
    await engine.dispose()


async def new_user(rec, name: str, email: str, whatsapp: str | None = None, mode: str = "personal") -> str:
    async with rec.sessionmaker() as db:
        user = User(name=name, email=email, whatsapp_number=whatsapp)
        db.add(user)
        await db.flush()
        db.add(AgentProfile(user_id=user.id, agent_name="Asha", mode=mode, relay_timeout_s=30, max_call_s=300))
        await db.commit()
        return user.id


def auth(user_id: str, role: str = "owner", email: str = "x@example.com") -> dict:
    return {"Authorization": f"Bearer {make_token(user_id, role, email)}"}


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def speak(session, audio=SPEECH):
    for frame in chunks(audio):
        await session.on_audio(frame)
    if session.response_task:
        await session.response_task
