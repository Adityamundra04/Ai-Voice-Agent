import pytest

from backend.pipeline import relay


@pytest.fixture(autouse=True)
def no_real_relay(monkeypatch):
    """Tests never send real WhatsApp messages: the global hub has no channels unless a test adds one."""
    monkeypatch.setattr(relay.relay_hub, "_channels", [])
    relay.relay_hub.sessions.clear()
