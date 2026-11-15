"""
Appointment slots: business hours per weekday, services with durations, a capacity
(how many appointments can run at the same time), and the appointments already booked.
Pure functions do the maths; the async helpers read/write the appointments table.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from backend.db.models import Appointment, Call
from backend.db.recorder import recorder
from backend.tools import scheduling as sch

DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DEFAULT_MINUTES = 30


class BookingError(ValueError):
    pass


@dataclass
class Service:
    name: str
    minutes: int = DEFAULT_MINUTES
    price: str | None = None


def services(biz: dict) -> list[Service]:
    out = []
    for s in biz.get("services") or []:
        try:
            out.append(Service(str(s["name"]).strip(), int(s.get("minutes") or DEFAULT_MINUTES), s.get("price")))
        except (KeyError, TypeError, ValueError):
            continue
    return [s for s in out if s.name]


def find_service(biz: dict, text: str | None) -> Service | None:
    """Service named in text (exact, then partial match), or the only service, or None."""
    items = services(biz)
    if not text:
        return items[0] if len(items) == 1 else None
    t = text.lower().strip()
    for s in items:
        if s.name.lower() == t:
            return s
    for s in items:
        if s.name.lower() in t or t in s.name.lower():
            return s
    return items[0] if len(items) == 1 else None


def day_hours(biz: dict, day: date, profile=None) -> tuple[time, time] | None:
    """Opening hours on a day: business hours table, else the owner's working hours/days. None = closed."""
    hours = biz.get("hours") or {}
    if hours:
        text = (hours.get(DAY_KEYS[day.weekday()]) or "").strip()
        if not text or text.lower() == "closed":
            return None
        return sch.parse_hours(text)
    if day.weekday() not in sch.working_days(profile):
        return None
    return sch.working_hours(profile)


def free_starts(biz: dict, day: date, minutes: int, booked: list[tuple[datetime, datetime]],
                current: datetime | None = None, profile=None) -> list[datetime]:
    """Start times on `day` where a `minutes`-long appointment fits under the capacity."""
    hours = day_hours(biz, day, profile)
    if hours is None:
        return []
    capacity = max(1, int(biz.get("slot_capacity") or 1))
    step = timedelta(minutes=15 if minutes < 30 else 30)
    length = timedelta(minutes=minutes)
    current = current or sch.now()
    cursor = datetime.combine(day, hours[0], sch.tz())
    close = datetime.combine(day, hours[1], sch.tz())
    starts = []
    while cursor + length <= close:
        if cursor > current:
            overlapping = sum(1 for s, e in booked if s < cursor + length and cursor < e)
            if overlapping < capacity:
                starts.append(cursor)
        cursor += step
    return starts


def booking_problem(biz: dict, start: datetime, minutes: int, booked: list[tuple[datetime, datetime]],
                    current: datetime | None = None, profile=None) -> str | None:
    """Rules checked in code before any appointment is saved."""
    current = current or sch.now()
    if start <= current:
        return "That time is in the past"
    hours = day_hours(biz, start.date(), profile)
    if hours is None:
        return f"Closed on {sch.DAY_NAMES[start.weekday()]}"
    end = start + timedelta(minutes=minutes)
    if start.time() < hours[0] or end.time() > hours[1] or end.date() != start.date():
        return f"Outside opening hours ({hours[0].strftime('%H:%M')}-{hours[1].strftime('%H:%M')})"
    capacity = max(1, int(biz.get("slot_capacity") or 1))
    if sum(1 for s, e in booked if s < end and start < e) >= capacity:
        return "That time is already fully booked"
    return None


def fmt_starts(starts: list[datetime], limit: int = 8) -> str:
    if not starts:
        return "no free times"
    shown = ", ".join(sch.fmt_time(s) for s in starts[:limit])
    return shown + (f" (and {len(starts) - limit} more)" if len(starts) > limit else "")


# ---------------- database ----------------
def utc(value: datetime) -> datetime:
    """Times are stored in UTC (same on PostgreSQL and SQLite)."""
    from datetime import timezone

    return value.astimezone(timezone.utc)


async def booked_on(user_id: str, day: date, db=None) -> list[tuple[datetime, datetime]]:
    start = utc(datetime.combine(day, time.min, sch.tz()))
    end = start + timedelta(days=1)

    async def run(session):
        rows = (await session.execute(select(Appointment.start, Appointment.end).where(
            Appointment.user_id == user_id, Appointment.status == "confirmed",
            Appointment.start < end, Appointment.end > start))).all()
        return [(_aware(s), _aware(e)) for s, e in rows]

    if db is not None:
        return await run(db)
    async with recorder.sessionmaker() as session:
        return await run(session)


def _aware(value: datetime) -> datetime:
    from datetime import timezone

    return value if value.tzinfo else value.replace(tzinfo=timezone.utc).astimezone(sch.tz())


async def book(user_id: str, biz: dict, start: datetime, service: Service, customer_name: str | None,
               customer_phone: str | None, call_id: str | None = None, notes: str | None = None,
               profile=None) -> dict:
    """Re-check the rules and capacity inside one transaction, then save. Raises BookingError."""
    if not (recorder.enabled and recorder.sessionmaker):
        raise BookingError("Bookings need the database")
    if call_id:  # the call row is written in the background; make sure it exists first (foreign key)
        try:
            await recorder.flush(timeout=3)
        except Exception:
            pass
    async with recorder.sessionmaker() as db:
        if call_id and await db.get(Call, call_id) is None:
            call_id = None
        booked = await booked_on(user_id, start.date(), db)
        problem = booking_problem(biz, start, service.minutes, booked, profile=profile)
        if problem:
            raise BookingError(problem)
        appt = Appointment(user_id=user_id, call_id=call_id, service=service.name, start=utc(start),
                           end=utc(start + timedelta(minutes=service.minutes)), customer_name=customer_name,
                           customer_phone=customer_phone, notes=notes)
        db.add(appt)
        await db.commit()
        return appointment_dict(appt)


def appointment_dict(a: Appointment) -> dict:
    return {"id": a.id, "service": a.service, "start": _aware(a.start).isoformat(), "end": _aware(a.end).isoformat(),
            "customer_name": a.customer_name, "customer_phone": a.customer_phone, "status": a.status,
            "notes": a.notes, "call_id": a.call_id}
