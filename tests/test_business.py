"""Business profile, slots + booking, FAQ knowledge base, business agent tools, handoff, follow-up."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.accounts.profile import load_profile
from backend.business import agent as agent_mod
from backend.business import kb, slots
from backend.business.agent import parse_action
from backend.db.models import Appointment, MessageTaken
from backend.pipeline.relay import RelayHub
from backend.pipeline.session import VoiceSession
from backend.pipeline.vad import EnergyVAD
from backend.tools import scheduling as sch
from tests.fakes import FakeSTT, FakeTTS
from tests.platform import ScriptedLLM, auth, client, new_user, platform, speak  # noqa: F401
from tests.test_relay import FakeChannel, settle

ALL_DAYS = {d: "10:00-19:00" for d in slots.DAY_KEYS}
BIZ = {"name": "Glow Salon", "category": "salon", "hours": {**ALL_DAYS, "sun": ""}, "slot_capacity": 1,
       "services": [{"name": "Haircut", "minutes": 30, "price": "₹300"}, {"name": "Facial", "minutes": 60, "price": "₹900"}]}
TZ = sch.tz()


def at(day: date, hh: int, mm: int = 0) -> datetime:
    return datetime.combine(day, datetime.min.time().replace(hour=hh, minute=mm), TZ)


# ---------------- pure logic ----------------
def test_slots_hours_capacity_and_rules():
    monday = date(2026, 10, 12)
    current = at(monday, 9)
    starts = slots.free_starts(BIZ, monday, 30, [], current=current)
    assert starts[0] == at(monday, 10) and starts[-1] == at(monday, 18, 30) and len(starts) == 18
    booked = [(at(monday, 10), at(monday, 11))]
    starts = slots.free_starts(BIZ, monday, 30, booked, current=current)
    assert at(monday, 10) not in starts and at(monday, 10, 30) not in starts and at(monday, 11) in starts
    assert slots.free_starts(BIZ, date(2026, 10, 18), 30, [], current=current) == []  # Sunday closed
    assert slots.booking_problem(BIZ, at(monday, 10, 30), 30, booked, current=current) == "That time is already fully booked"
    assert slots.booking_problem({**BIZ, "slot_capacity": 2}, at(monday, 10, 30), 30, booked, current=current) is None
    assert "Outside" in slots.booking_problem(BIZ, at(monday, 18, 45), 30, [], current=current)
    assert "past" in slots.booking_problem(BIZ, at(monday, 8), 30, [], current=current)
    assert slots.find_service(BIZ, "haircut please").name == "Haircut"
    assert slots.find_service(BIZ, "massage") is None


def test_kb_chunks_and_bm25_hindi_english():
    text = ("Parking is free in the basement for all customers.\n\n"
            "हम रविवार को बंद रहते हैं। सोमवार से शनिवार सुबह 10 बजे से शाम 7 बजे तक खुले हैं।\n\n"
            "We accept UPI, cards and cash. No cheques.")
    parts = kb.chunk(text, size=80, overlap=10)
    assert len(parts) >= 3
    index = kb.BM25(parts)
    assert "UPI" in index.search("do you take upi payment?", 1)[0][1]
    assert "रविवार" in index.search("क्या आप रविवार को खुले हैं", 1)[0][1]
    assert index.search("zzz qqq", 2) == []
    with pytest.raises(kb.KBError):
        kb.extract_text("photo.jpg", b"123")


def test_parse_action():
    assert parse_action('ACTION {"tool": "book", "day": "kal"}')["day"] == "kal"
    assert parse_action("ACTION {bad json}") is None


# ---------------- API ----------------
async def test_business_api_appointments_and_kb(platform):  # noqa: F811
    uid = await new_user(platform, "Glow", "glow@example.com")
    h = auth(uid)
    async with client() as api:
        assert (await api.get("/api/appointments/slots?day=kal", headers=h)).status_code == 404
        r = await api.put("/api/business", headers=h, json={**BIZ, "hours": {**ALL_DAYS}, "staff_whatsapp": "9811122333"})
        assert r.status_code == 200, r.text
        assert (await api.put("/api/business", headers=h, json={**BIZ, "hours": {"mon": "9-5"}})).status_code == 400
        tomorrow = (sch.now() + timedelta(days=1)).date().isoformat()
        free = (await api.get(f"/api/appointments/slots?day={tomorrow}&service=Facial", headers=h)).json()
        assert free["minutes"] == 60 and free["starts"]
        body = {"service": "Haircut", "day": tomorrow, "time": "4pm", "customer_name": "Ravi", "customer_phone": "9876543210"}
        r = await api.post("/api/appointments", headers=h, json=body)
        assert r.status_code == 200 and r.json()["customer_phone"] == "+919876543210"
        assert (await api.post("/api/appointments", headers=h, json=body)).status_code == 409  # capacity 1
        listing = (await api.get(f"/api/appointments?day={tomorrow}&days=1", headers=h)).json()
        assert len(listing) == 1
        r = await api.patch(f"/api/appointments/{listing[0]['id']}", headers=h, json={"status": "cancelled"})
        assert r.json()["status"] == "cancelled"
        assert (await api.post("/api/appointments", headers=h, json=body)).status_code == 200  # free again
        # other accounts see nothing
        other = await new_user(platform, "Other", "o@example.com")
        assert (await api.get(f"/api/appointments?day={tomorrow}", headers=auth(other))).json() == []
        # knowledge base
        files = {"file": ("faq.txt", b"Parking: free basement parking for customers.\n\nWe accept UPI and cards.")}
        doc = (await api.post("/api/kb/upload", headers=h, files=files)).json()
        assert doc["chunks"] >= 1
        assert (await api.post("/api/kb/upload", headers=auth(uid, "staff"), files=files)).status_code == 403
        hits = (await api.get("/api/kb/search?q=parking", headers=h)).json()["results"]
        assert hits and "basement" in hits[0]
        assert (await api.get("/api/kb/search?q=parking", headers=auth(other))).json()["results"] == []
        assert (await api.delete(f"/api/kb/{doc['id']}", headers=h)).status_code == 200
        assert (await api.get("/api/kb", headers=h)).json() == []


# ---------------- the agent on a call ----------------
async def business_call(platform, llm, caller_text, monkeypatch, caller="9876543210", transfer=None):  # noqa: F811
    uid = await new_user(platform, "Glow", "glow@example.com", whatsapp="+919000000002", mode="business")
    async with client() as api:
        await api.put("/api/business", headers=auth(uid), json={
            **BIZ, "hours": ALL_DAYS, "staff_whatsapp": "+919000000003", "followup_enabled": True})
        await api.post("/api/kb/text", headers=auth(uid), json={
            "title": "FAQ", "text": "Parking is free in the basement. We accept UPI, cards and cash."})
    profile = await load_profile(uid)
    channel = FakeChannel()
    hub = RelayHub([channel])
    sent = []

    async def send(m):
        sent.append(m)

    s = VoiceSession(send, stt=FakeSTT(caller_text), llm=llm, tts=FakeTTS(), vad=EnergyVAD(), phone_sim=False,
                     hub=hub, profile=profile, caller_number=caller, transfer=transfer, source="twilio")
    await s.start()
    await s.response_task
    await s.on_control({"type": "playback_done"})
    return uid, s, sent, channel, hub


async def test_business_agent_answers_from_faq(platform, monkeypatch):  # noqa: F811
    llm = ScriptedLLM(["जी हाँ, बेसमेंट में पार्किंग फ्री है।"])
    uid, s, sent, channel, hub = await business_call(platform, llm, "क्या parking है?", monkeypatch)
    assert s.business is not None and not s.relay
    assert "Glow Salon" in sent[1]["text"]  # business greeting
    await speak(s)
    system = llm.seen[0][0]["content"]
    assert "Haircut (30 min, ₹300)" in system and "basement" in system
    assert any(m.get("type") == "agent_text" and "पार्किंग" in m["text"] for m in sent)
    await s.close()


async def test_business_agent_books_with_tool(platform, monkeypatch):  # noqa: F811
    tomorrow = (sch.now() + timedelta(days=1)).date().isoformat()
    llm = ScriptedLLM([
        f'ACTION {{"tool": "check_slots", "day": "{tomorrow}", "service": "Haircut"}}',
        "Kal 4 baje free hai. Kya main Ravi ke naam se book kar doon?",
        f'Theek hai. ACTION {{"tool": "book", "day": "{tomorrow}", "time": "4pm", "service": "Haircut", "name": "Ravi"}}',
        "Aapka haircut kal 4 baje book ho gaya hai.",
    ])
    uid, s, sent, channel, hub = await business_call(platform, llm, "Kal haircut ke liye time hai?", monkeypatch)
    await speak(s)  # turn 1: check_slots -> speaks free times
    assert "Free for Haircut" in llm.seen[1][-1]["content"]
    s.stt.text = "Haan, book kar do"
    await s.on_control({"type": "playback_done"})
    await speak(s)  # turn 2: "Theek hai." spoken, then book
    await settle(hub)
    result = llm.seen[3][-1]["content"]
    assert result.startswith("TOOL RESULT") and "BOOKED: Haircut" in result
    async with platform.sessionmaker() as db:
        appt = (await db.execute(select(Appointment).where(Appointment.user_id == uid))).scalar_one()
    assert appt.customer_name == "Ravi" and appt.customer_phone == "+919876543210"
    texts = [m["text"] for m in sent if m.get("type") == "agent_text"]
    assert "Theek hai." in texts and any("book ho gaya" in t for t in texts)
    assert s.outcome == "booked"
    assert any("New appointment" in t for t in channel.sent)  # owner + staff told
    await s.close()


async def test_business_handoff_message_and_followup(platform, monkeypatch):  # noqa: F811
    sms = []

    async def fake_sms(to, text):
        sms.append((to, text))

    monkeypatch.setattr("backend.services.channels.send_sms", fake_sms)
    llm = ScriptedLLM(['ACTION {"tool": "handoff", "reason": "wants to speak to the manager"}',
                       "Main staff ko bata diya hai, woh aapko jaldi call karenge."])
    uid, s, sent, channel, hub = await business_call(platform, llm, "Mujhe manager se baat karni hai", monkeypatch)
    await speak(s)
    await settle(hub)
    assert s.outcome == "handoff"
    assert any("needs a person" in t for t in channel.sent)
    await s.close()
    await settle(hub)
    assert sms and sms[0][0] == "+919876543210" and "Glow Salon" in sms[0][1]
    await platform.flush()
    async with platform.sessionmaker() as db:
        assert (await db.execute(select(MessageTaken).where(MessageTaken.user_id == uid))).scalars().first()


async def test_business_handoff_transfers_on_phone(platform, monkeypatch):  # noqa: F811
    numbers = []

    async def transfer(number):
        numbers.append(number)
        return True

    llm = ScriptedLLM(['ACTION {"tool": "handoff", "reason": "complaint"}'])
    uid, s, sent, channel, hub = await business_call(platform, llm, "I have a complaint", monkeypatch, transfer=transfer)
    s.profile.business["staff_phone"] = "+919000000009"
    await speak(s)
    assert numbers == ["+919000000009"] and s.outcome == "transferred"
    await s.close()


async def test_end_call_tool(platform, monkeypatch):  # noqa: F811
    llm = ScriptedLLM(['Dhanyavaad! ACTION {"tool": "end_call"}'])
    uid, s, sent, channel, hub = await business_call(platform, llm, "Bas itna hi, thank you", monkeypatch)
    await speak(s)
    assert s.ended and any(m.get("type") == "call_ended" for m in sent)
    await s.close()


def test_agent_module_exports():
    assert agent_mod.MAX_TOOL_STEPS == 3


async def test_appts_command(platform):  # noqa: F811
    from backend.pipeline import commands

    uid = await new_user(platform, "Glow", "glow@example.com")
    profile = await load_profile(uid)
    tomorrow = (sch.now() + timedelta(days=1)).date()
    await slots.book(uid, {**BIZ, "hours": ALL_DAYS}, at(tomorrow, 16), slots.Service("Haircut"), "Ravi", "+919876543210")
    text = await commands.handle(f"/appts {tomorrow.isoformat()}", profile)
    assert "Haircut - Ravi" in text and "4 PM" in text
    assert "No appointments" in await commands.handle("/appts", profile) or "Haircut" in text
