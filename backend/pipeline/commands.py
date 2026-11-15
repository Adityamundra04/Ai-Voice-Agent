"""
Owner commands that work at any time, with or without a call (sent on WhatsApp):
  /free [day]                 your free slots
  /mail <words>               recent emails matching the words
  /vip <number> [name]        mark a VIP (greeted by name, you are alerted, transfer offered)
  /block <number> [name]      calls from this number are ended politely
  /unblock <number>           remove from the block list
  /contacts                   list VIPs and blocked numbers
  /appts [day]                business mode: appointments for a day (default today)
  /help                       this list
Call commands (/book, /msg, /end, /transfer) are handled by the active call.
"""

import re

from backend.pipeline.understanding import normalize_phone

HELP_TEXT = (
    "During a call: just reply to talk to the caller. /book kal 4pm [email] = book a meeting, "
    "/msg = take a message, /end = end the call, /transfer = put the call through to you.\n"
    "Anytime: /free kal, /mail <words>, /vip <number> <name>, /block <number>, /unblock <number>, /contacts, "
    "/appts kal (business appointments)."
)

GLOBAL = ("/free", "/mail", "/vip", "/block", "/unblock", "/contacts", "/appts", "/help")


def is_global(text: str) -> bool:
    word = text.strip().split(" ", 1)[0].lower()
    return word in GLOBAL


def _number_and_name(arg: str) -> tuple[str | None, str | None]:
    m = re.match(r"^\s*([+\d][\d\s-]{8,16}\d)\s*(.*)$", arg)
    if not m:
        return None, None
    return normalize_phone(m.group(1)), (m.group(2).strip() or None)


async def handle(text: str, profile=None) -> str:
    """Run a global command for an owner (profile None = the .env owner)."""
    from backend.pipeline.relay import free_text
    from backend.tools import contacts, gmail

    uid = profile.user_id if profile is not None and not profile.is_default else None

    word, _, arg = text.strip().partition(" ")
    word = word.lower()
    if word == "/help":
        return HELP_TEXT
    if word == "/appts":
        return await appointments_text(arg, uid)
    if word == "/free":
        return await free_text(arg, profile=profile)
    if word == "/mail":
        client = gmail.gmail_for(profile)
        if client is None:
            return "Gmail not connected: connect it in the dashboard (or set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env)."
        if not arg.strip():
            return "Usage: /mail <words>, e.g. /mail Ravi invoice"
        try:
            results = await client.search(arg.split(), limit=5)
        except Exception as exc:
            return f"Gmail error: {exc}"
        return gmail.format_results(results) if results else "No recent emails found."
    try:
        if word == "/contacts":
            people = [c for c in await contacts.list_contacts(user_id=uid) if c["is_vip"] or c["is_blocked"]]
            if not people:
                return "No VIPs or blocked numbers yet. Add with /vip <number> <name>."
            return "\n".join(f"{'⭐' if c['is_vip'] else '🚫'} {c['name']} {c['phone']}" for c in people)
        number, name = _number_and_name(arg)
        if not number:
            return f"Usage: {word} <phone number> [name], e.g. {word} 9876543210 Ravi"
        if word == "/vip":
            c = await contacts.upsert(number, name=name, vip=True, blocked=False, user_id=uid)
            return f"⭐ {c['name']} ({c['phone']}) is now a VIP."
        if word == "/block":
            c = await contacts.upsert(number, name=name, blocked=True, vip=False, user_id=uid)
            return f"🚫 {c['phone']} blocked. Their calls will be ended politely."
        if word == "/unblock":
            c = await contacts.upsert(number, blocked=False, user_id=uid)
            return f"✅ {c['phone']} unblocked."
    except contacts.ContactsUnavailable as exc:
        return str(exc)
    except ValueError as exc:
        return str(exc)
    return HELP_TEXT


async def appointments_text(arg: str, user_id: str | None) -> str:
    from backend.business import slots
    from backend.db.recorder import recorder
    from backend.tools import scheduling as sch

    uid = user_id or recorder.user_id
    if not (recorder.enabled and recorder.sessionmaker and uid):
        return "Database not connected, appointments are unavailable."
    day = sch.find_day(arg) or sch.now().date()
    from datetime import datetime, time, timedelta

    from sqlalchemy import select

    from backend.db.models import Appointment

    start = slots.utc(datetime.combine(day, time.min, sch.tz()))
    async with recorder.sessionmaker() as db:
        rows = (await db.execute(select(Appointment).where(
            Appointment.user_id == uid, Appointment.status == "confirmed",
            Appointment.start >= start, Appointment.start < start + timedelta(days=1)).order_by(Appointment.start))).scalars().all()
    if not rows:
        return f"No appointments on {sch.fmt_day(day)}."
    lines = [f"{sch.fmt_time(slots._aware(a.start))} {a.service} - {a.customer_name or '?'} {a.customer_phone or ''}".strip() for a in rows]
    return f"📅 {sch.fmt_day(day)}:\n" + "\n".join(lines)
