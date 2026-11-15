import pytest

from backend.pipeline import relay


@pytest.fixture(autouse=True)
def no_real_relay(monkeypatch):
    """Tests never send real WhatsApp messages: the global hub has no channels unless a test adds one."""
    monkeypatch.setattr(relay.relay_hub, "_channels", [])
    relay.relay_hub.sessions.clear()


@pytest.fixture(autouse=True)
def no_real_database(monkeypatch):
    """Tests never write to your real Postgres: the global recorder stays off unless a test starts its own."""
    from backend.db import recorder as recorder_mod

    async def _noop(*args, **kwargs):
        return None

    monkeypatch.setattr(recorder_mod.recorder, "start", _noop)
    monkeypatch.setattr(recorder_mod.recorder, "enabled", False)


@pytest.fixture(autouse=True)
def no_real_google(monkeypatch):
    """Tests never touch your real Google Calendar or Gmail."""
    from backend.tools import calendar, gmail

    monkeypatch.setattr(calendar, "_calendar", None)
    monkeypatch.setattr(calendar, "_loaded", True)
    monkeypatch.setattr(gmail, "_gmail", None)
    monkeypatch.setattr(gmail, "_loaded", True)
