"""Login, roles, settings, integrations, isolation between accounts, export/delete, metrics."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import func, select

from backend.accounts import auth as auth_mod
from backend.accounts import crypto
from backend.accounts.profile import load_profile
from backend.accounts.resolve import profile_for_called_number, profile_for_whatsapp
from backend.config import settings
from backend.db.models import Call, CallTurn, Contact, Integration, PhoneNumber, User
from backend.pipeline.relay import RelayHub
from backend.pipeline.session import VoiceSession
from backend.pipeline.vad import EnergyVAD
from backend.routes.metrics import summarize
from tests.fakes import FakeLLM, FakeSTT, FakeTTS
from tests.platform import auth, client, new_user, platform, speak  # noqa: F401
from tests.test_relay import FakeChannel, settle


@pytest.fixture
def codes(monkeypatch):
    sent = {}

    async def deliver(email, code):
        sent[email] = code

    monkeypatch.setattr(auth_mod, "_deliver", deliver)
    return sent


async def test_otp_login_flow(platform, codes, monkeypatch):  # noqa: F811
    uid = await new_user(platform, "Meera", "meera@example.com")
    async with client() as api:
        assert (await api.post("/api/auth/request-code", json={"email": "Meera@Example.com"})).status_code == 200
        code = codes["meera@example.com"]
        wrong = "000000" if code != "000000" else "111111"
        assert (await api.post("/api/auth/verify", json={"email": "meera@example.com", "code": wrong})).status_code == 401
        r = await api.post("/api/auth/verify", json={"email": "meera@example.com", "code": code})
        assert r.status_code == 200 and r.json()["role"] == "owner"
        token = r.json()["token"]
        me = (await api.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})).json()
        assert me["user_id"] == uid and me["owner_name"] == "Meera"
        # a code works once
        assert (await api.post("/api/auth/verify", json={"email": "meera@example.com", "code": code})).status_code == 401
        assert (await api.get("/api/auth/me", headers={"Authorization": "Bearer junk.token"})).status_code == 401


async def test_signup_only_when_allowed(platform, codes, monkeypatch):  # noqa: F811
    async with client() as api:
        await api.post("/api/auth/request-code", json={"email": "new@example.com"})
        assert "new@example.com" not in codes  # sign-up off: no code is sent, same answer
        monkeypatch.setattr(settings, "ALLOW_SIGNUP", True)
        await api.post("/api/auth/request-code", json={"email": "new@example.com"})
        r = await api.post("/api/auth/verify", json={"email": "new@example.com", "code": codes["new@example.com"], "name": "Neha"})
        assert r.status_code == 200
    async with platform.sessionmaker() as db:
        assert (await db.execute(select(User).where(User.email == "new@example.com"))).scalar_one().name == "Neha"


async def test_production_requires_login(platform, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "APP_ENV", "production")
    async with client() as api:
        assert (await api.get("/api/calls")).status_code == 401
        assert (await api.get("/api/calls", headers=auth(platform.user_id))).status_code == 200


async def test_accounts_cannot_see_each_other(platform):  # noqa: F811
    a = await new_user(platform, "A", "a@example.com")
    b = await new_user(platform, "B", "b@example.com")
    async with platform.sessionmaker() as db:
        db.add(Call(id="call-a", user_id=a, provider_call_id="browser:aaaa"))
        db.add(CallTurn(call_id="call-a", user_id=a, speaker="caller", text="secret of A"))
        db.add(Contact(user_id=a, name="Ravi", phone="+919876543210", is_vip=True))
        await db.commit()
    async with client() as api:
        assert len((await api.get("/api/calls", headers=auth(a))).json()) == 1
        assert (await api.get("/api/calls", headers=auth(b))).json() == []
        assert (await api.get("/api/calls/call-a", headers=auth(b))).status_code == 404
        assert (await api.get("/api/calls?q=secret", headers=auth(b))).json() == []
        assert len((await api.get("/api/calls?q=secret", headers=auth(a))).json()) == 1
        contacts_a = (await api.get("/api/contacts", headers=auth(a))).json()
        assert len(contacts_a) == 1 and (await api.get("/api/contacts", headers=auth(b))).json() == []
        assert (await api.delete(f"/api/contacts/{contacts_a[0]['id']}", headers=auth(b))).status_code == 404
        export_b = (await api.get("/api/account/export", headers=auth(b))).json()
        assert export_b["calls"] == [] and export_b["contacts"] == []


async def test_settings_roles_and_profile(platform):  # noqa: F811
    uid = await new_user(platform, "Kiran", "k@example.com")
    async with client() as api:
        r = await api.put("/api/settings", headers=auth(uid), json={
            "agent_name": "Tara", "owner_whatsapp": "98111 22333", "relay_timeout_s": 45,
            "working_hours": "09:00-17:00", "tools": {"gmail": False}, "rules": "Mention we are closed on Diwali."})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["agent_name"] == "Tara" and data["owner_whatsapp"] == "+919811122333"
        assert data["relay_timeout_s"] == 45 and data["tools"]["gmail"] is False
        assert (await api.put("/api/settings", headers=auth(uid), json={"greeting": "Hello, how can I help?"})).status_code == 400
        assert (await api.put("/api/settings", headers=auth(uid), json={"working_hours": "9-5"})).status_code == 400
        assert (await api.put("/api/settings", headers=auth(uid, "staff"), json={"agent_name": "X"})).status_code == 403
        assert (await api.get("/api/settings", headers=auth(uid, "staff"))).status_code == 200
    p = await load_profile(uid)
    assert p.agent_name == "Tara" and p.relay_timeout_s == 45 and not p.tool("gmail")
    from backend.pipeline import prompts

    assert "Diwali" in prompts.get_system_prompt(p) and "Tara" in prompts.greeting(profile=p)


async def test_gmail_secret_is_encrypted(platform):  # noqa: F811
    uid = await new_user(platform, "G", "g@example.com")
    async with client() as api:
        r = await api.put("/api/integrations/gmail", headers=auth(uid),
                          json={"address": "g@gmail.com", "app_password": "abcd efgh ijkl mnop", "test": False})
        assert r.status_code == 200 and r.json()["gmail"]["connected"]
        export = (await api.get("/api/account/export", headers=auth(uid))).json()
    assert "abcdefghijklmnop" not in str(export)
    async with platform.sessionmaker() as db:
        row = (await db.execute(select(Integration).where(Integration.user_id == uid))).scalar_one()
    assert "abcd" not in row.encrypted_tokens and crypto.decrypt(row.encrypted_tokens)["app_password"] == "abcdefghijklmnop"
    p = await load_profile(uid)
    assert p.gmail_address == "g@gmail.com" and p.gmail_password == "abcdefghijklmnop"


async def test_phone_number_routes_calls_to_its_account(platform):  # noqa: F811
    uid = await new_user(platform, "Clinic", "c@example.com")
    async with client() as api:
        assert (await api.post("/api/integrations/phone", headers=auth(uid),
                               json={"provider": "twilio", "number": "+1 415 555 0100"})).status_code == 200
        assert (await api.post("/api/integrations/phone", headers=auth(platform.user_id),
                               json={"provider": "twilio", "number": "+14155550100"})).status_code == 409
    assert (await profile_for_called_number("+14155550100")).user_id == uid
    assert (await profile_for_called_number("+14155550199")).is_default
    async with platform.sessionmaker() as db:
        assert (await db.execute(select(func.count()).select_from(PhoneNumber))).scalar() == 1


async def test_relay_reply_only_reaches_own_calls(platform, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "OWNER_WHATSAPP", "+919000000001")
    b = await new_user(platform, "Bina", "bina@example.com", whatsapp="+919000000002")
    channel = FakeChannel()
    hub = RelayHub([channel])
    sent_a, sent_b = [], []

    async def send_a(m):
        sent_a.append(m)

    async def send_b(m):
        sent_b.append(m)

    prof_b = await load_profile(b)
    a_call = VoiceSession(send_a, stt=FakeSTT("मैं रवि हूँ"), llm=FakeLLM(["A reply"]), tts=FakeTTS(), vad=EnergyVAD(),
                          phone_sim=False, relay=True, hub=hub)
    b_call = VoiceSession(send_b, stt=FakeSTT("I am Sunil"), llm=FakeLLM(["B reply"]), tts=FakeTTS(), vad=EnergyVAD(),
                          phone_sim=False, relay=True, hub=hub, profile=prof_b)
    for s in (a_call, b_call):
        await s.start()
        await s.response_task
        await s.on_control({"type": "playback_done"})
        await speak(s)
    await settle(hub)
    assert b_call.owner_to == "+919000000002"
    # Bina's WhatsApp reply goes to Bina's call only (even though A's call is the most recent too)
    owner_b = await profile_for_whatsapp("whatsapp:+919000000002")
    assert owner_b.user_id == b
    await hub.handle_owner_message("Haan bolo", owner_b)
    await settle(hub)
    await b_call.response_task
    assert any(m.get("type") == "owner_message" for m in sent_b)
    assert not any(m.get("type") == "owner_message" for m in sent_a)
    # a stranger is ignored
    assert await profile_for_whatsapp("whatsapp:+919999999999") is None
    for s in (a_call, b_call):
        await s.close()


async def test_delete_account_erases_everything(platform):  # noqa: F811
    uid = await new_user(platform, "Del", "del@example.com")
    async with platform.sessionmaker() as db:
        db.add(Call(id="c1", user_id=uid))
        db.add(CallTurn(call_id="c1", user_id=uid, speaker="caller", text="hi"))
        db.add(Contact(user_id=uid, name="X", phone="+919811111111"))
        await db.commit()
    async with client() as api:
        assert (await api.request("DELETE", "/api/account", headers=auth(uid), json={"confirm": "no"})).status_code == 400
        assert (await api.request("DELETE", "/api/account", headers=auth(uid, "admin"), json={"confirm": "DELETE"})).status_code == 403
        assert (await api.request("DELETE", "/api/account", headers=auth(uid), json={"confirm": "DELETE"})).status_code == 200
    async with platform.sessionmaker() as db:
        for model in (User, Call, CallTurn, Contact):
            n = (await db.execute(select(func.count()).select_from(model).where(
                (model.id if model is User else model.user_id) == uid))).scalar()
            assert n == 0, model


async def test_team_staff_login_and_limits(platform, codes):  # noqa: F811
    uid = await new_user(platform, "Salon", "salon@example.com")
    async with client() as api:
        r = await api.post("/api/team", headers=auth(uid), json={"email": "staff@example.com", "name": "Pooja"})
        assert r.status_code == 200 and r.json()[0]["role"] == "staff"
        assert (await api.post("/api/team", headers=auth(uid, "admin"), json={"email": "x@example.com", "role": "admin"})).status_code == 403
        await api.post("/api/auth/request-code", json={"email": "staff@example.com"})
        r = await api.post("/api/auth/verify", json={"email": "staff@example.com", "code": codes["staff@example.com"]})
        assert r.json()["role"] == "staff"
        staff = {"Authorization": f"Bearer {r.json()['token']}"}
        assert (await api.get("/api/calls", headers=staff)).status_code == 200
        assert (await api.put("/api/settings", headers=staff, json={"agent_name": "Z"})).status_code == 403
        assert (await api.get("/api/account/export", headers=staff)).status_code == 403


def test_metrics_summary():
    t0 = datetime(2026, 10, 10, 6, tzinfo=timezone.utc)
    rows = [
        (NS(started_at=t0, ended_at=t0 + timedelta(minutes=3), outcome="relayed"),
         NS(stages={"first_audio": {"count": 2, "p50": 800, "p95": 1200}}, barge_ins=2), NS(total_inr=2.4)),
        (NS(started_at=t0 + timedelta(days=1), ended_at=None, outcome="message"), None, None),
    ]
    out = summarize(rows, 3, today=(t0 + timedelta(days=1)).date())
    assert out["calls"] == 2 and out["per_day"][-1]["calls"] == 1 and out["per_day"][-2]["calls"] == 1
    assert out["cost_per_min_inr"] == 0.8 and out["latency"]["first_audio"]["p50"] == 800
    assert out["outcomes"] == {"relayed": 1, "message": 1}


async def test_metrics_api_and_retention(platform, monkeypatch):  # noqa: F811
    from backend.accounts.retention import purge_once

    old = datetime.now(timezone.utc) - timedelta(days=400)
    async with platform.sessionmaker() as db:
        db.add(Call(id="old", user_id=platform.user_id, started_at=old, purpose="old stuff"))
        db.add(CallTurn(call_id="old", user_id=platform.user_id, speaker="caller", text="old", started_at=old))
        db.add(Call(id="new", user_id=platform.user_id))
        await db.commit()
    async with client() as api:
        m = (await api.get("/api/metrics?days=7")).json()
    assert m["calls"] == 1
    monkeypatch.setattr(settings, "TRANSCRIPT_RETENTION_DAYS", 180)
    assert await purge_once() == 1
    async with platform.sessionmaker() as db:
        assert (await db.get(Call, "old")).purpose is None
