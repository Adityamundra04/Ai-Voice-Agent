"""Contacts API, dashboard password, and Google voices (mocked)."""

import base64

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.config import settings
from backend.main import app
from backend.services import tts as tts_mod
from tests.test_features import live_db  # noqa: F401  (fixture)


@pytest.fixture
async def api():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_contacts_api_crud(live_db, api):  # noqa: F811
    r = await api.post("/api/contacts", json={"phone": "98765 43210", "name": "Ravi", "is_vip": True})
    assert r.status_code == 200 and r.json()["is_vip"] is True
    cid = r.json()["id"]
    r = await api.post("/api/contacts", json={"phone": "+919876543210", "is_blocked": True})
    assert r.json()["id"] == cid and r.json()["name"] == "Ravi" and r.json()["is_blocked"] is True
    assert len((await api.get("/api/contacts")).json()) == 1
    assert (await api.post("/api/contacts", json={"phone": "12"})).status_code == 400
    assert (await api.delete(f"/api/contacts/{cid}")).status_code == 200
    assert (await api.delete(f"/api/contacts/{cid}")).status_code == 404


async def test_contacts_api_without_database(api):
    assert (await api.get("/api/contacts")).status_code == 503


async def test_dashboard_password(live_db, api, monkeypatch):  # noqa: F811
    from backend.db.base import get_session

    async def session():
        async with live_db.sessionmaker() as db:
            yield db

    app.dependency_overrides[get_session] = session
    monkeypatch.setattr(settings, "DASHBOARD_PASSWORD", "pw123")
    assert (await api.get("/api/contacts")).status_code == 401
    assert (await api.get("/api/calls")).status_code == 401
    ok = {"Authorization": "Bearer pw123"}
    assert (await api.get("/api/contacts", headers=ok)).status_code == 200
    try:
        assert (await api.get("/api/calls", headers=ok)).status_code == 200
    finally:
        app.dependency_overrides.clear()


def _service_account(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    path = tmp_path / "sa.json"
    import json

    path.write_text(json.dumps({"type": "service_account", "client_email": "bot@p.iam.gserviceaccount.com",
                                "private_key": pem, "token_uri": "https://oauth2.googleapis.com/token"}))
    return str(path)


async def test_google_tts_voice_and_request(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "TTS_PROVIDER", "google")
    monkeypatch.setattr(settings, "DEFAULT_LANGUAGE", "en")
    monkeypatch.setattr(settings, "TTS_VOICE", "")
    monkeypatch.setattr(settings, "GOOGLE_TTS_CREDENTIALS", _service_account(tmp_path))
    monkeypatch.setattr(tts_mod, "_google", None)
    provider = tts_mod.get_tts_provider()
    assert isinstance(provider, tts_mod.GoogleTTSProvider)

    async def token():
        return "tok"

    monkeypatch.setattr(provider.auth, "token", token)
    seen = {}

    class FakeClient:
        async def post(self, url, json, headers):
            seen.update(url=url, body=json, headers=headers)
            return httpx.Response(200, json={"audioContent": base64.b64encode(b"MP3").decode()})

    monkeypatch.setattr("backend.services.llm.get_http_client", lambda: FakeClient())
    assert await provider.synthesize("नमस्ते जी") == b"MP3"
    assert seen["body"]["voice"] == {"languageCode": "hi-IN", "name": "hi-IN-Wavenet-A"}
    assert seen["headers"]["Authorization"] == "Bearer tok"
    await provider.synthesize("Hello")
    assert seen["body"]["voice"]["name"] == "en-IN-Wavenet-A"


def test_google_tts_without_key_falls_back_to_edge(monkeypatch):
    monkeypatch.setattr(settings, "TTS_PROVIDER", "google")
    monkeypatch.setattr(settings, "GOOGLE_TTS_CREDENTIALS", "")
    monkeypatch.setattr(settings, "GOOGLE_SERVICE_ACCOUNT_FILE", "")
    monkeypatch.setattr(tts_mod, "_google", None)
    assert isinstance(tts_mod.get_tts_provider(), tts_mod.EdgeTTSProvider)
