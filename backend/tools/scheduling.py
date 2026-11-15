"""
Pure scheduling helpers (no network): parse days/times in Hindi or English,
find free slots inside working hours, and format them.
"""

import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from backend.config import settings

WEEKDAYS = {
    0: ["monday", "mon", "somvar", "somwar", "सोमवार"],
    1: ["tuesday", "tue", "tues", "mangalvar", "mangalwar", "मंगलवार"],
    2: ["wednesday", "wed", "budhvar", "budhwar", "बुधवार"],
    3: ["thursday", "thu", "thurs", "guruvar", "guruwar", "veervar", "गुरुवार", "वीरवार"],
    4: ["friday", "fri", "shukravar", "shukrawar", "शुक्रवार"],
    5: ["saturday", "sat", "shanivar", "shaniwar", "शनिवार"],
    6: ["sunday", "ravivar", "raviwar", "रविवार", "itwar", "इतवार"],
}
RELATIVE = {
    0: ["today", "aaj", "आज"],
    1: ["tomorrow", "tmrw", "kal", "कल"],  # "kal" can mean yesterday too; for scheduling it means tomorrow
    2: ["day after tomorrow", "parso", "parson", "परसों"],
}
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def tz() -> ZoneInfo:
    return ZoneInfo(settings.OWNER_TIMEZONE)


def now() -> datetime:
    return datetime.now(tz())


def parse_hours(text: str) -> tuple[time, time]:
    start, end = text.replace(" ", "").split("-")
    return time.fromisoformat(start), time.fromisoformat(end)


def working_hours(profile=None) -> tuple[time, time]:
    """Owner's working hours: from their profile (dashboard), else WORKING_HOURS in .env."""
    return parse_hours(profile.working_hours if profile is not None else settings.WORKING_HOURS)


def working_days(profile=None) -> set[int]:
    text = profile.working_days if profile is not None else settings.WORKING_DAYS
    names = [d.strip().lower()[:3] for d in text.split(",") if d.strip()]
    return {i for i in range(7) if DAY_NAMES[i][:3].lower() in names}


def _words(text: str) -> str:
    return " " + re.sub(r"[^\wऀ-ॿ/:-]+", " ", text.lower()) + " "


def find_day(text: str, today: date | None = None) -> date | None:
    """First day mentioned in free text ("kal", "Thursday", "गुरुवार", "12/10", "2026-10-12"), else None."""
    today = today or now().date()
    t = _words(text)
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"\b(\d{1,2})/(\d{1,2})\b", t)  # Indian order: day/month
    if m:
        d = date(today.year, int(m[2]), int(m[1]))
        return d if d >= today else date(today.year + 1, d.month, d.day)
    for offset in (2, 0, 1):  # check "day after tomorrow" before "tomorrow"
        if any(f" {w} " in t for w in RELATIVE[offset]):
            return today + timedelta(days=offset)
    for wd, names in WEEKDAYS.items():
        if any(f" {w} " in t for w in names):
            return today + timedelta(days=(wd - today.weekday()) % 7)
    return None


def find_time(text: str) -> time | None:
    """4pm, 4:30 pm, 16:30, "4 baje" (afternoon if 1-7), "शाम 5 बजे"."""
    t = _words(text)
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", t)
    if m:
        h = int(m[1]) % 12 + (12 if m[3] == "pm" else 0)
        return time(h, int(m[2] or 0))
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if m:
        return time(int(m[1]), int(m[2]))
    # no \b after बजे: Devanagari vowel signs are not "word" characters for re
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(baje|बजे)(?![a-z])", t)
    if m:
        h = int(m[1])
        evening = any(w in t for w in ("shaam", "sham", "शाम", "raat", "रात", "dopahar", "दोपहर"))
        if h <= 12 and (evening or 1 <= h <= 7):
            h = h % 12 + 12
        return time(h, int(m[2] or 0))
    return None


def parse_booking(arg: str, today: date | None = None, default_minutes: int | None = None) -> tuple[datetime, int]:
    """'/book' argument -> (start, minutes). Example: 'kal 4pm', 'thu 16:30 45', '12/10 11am'."""
    day = find_day(arg, today)
    at = find_time(arg)
    if at is None:
        raise ValueError("I couldn't find a time")
    day = day or (today or now().date())
    rest = re.sub(r"\d{1,2}(:\d{2})?\s*(am|pm|baje|बजे)|\d{1,2}:\d{2}|\d{1,2}/\d{1,2}|\d{4}-\d{2}-\d{2}", " ", arg.lower())
    m = re.search(r"\b(\d{2,3})\s*(m|min|mins|minutes)?\b", rest)
    minutes = int(m[1]) if m else (default_minutes or settings.MEETING_MINUTES)
    if not 10 <= minutes <= 240:
        raise ValueError("Meeting length must be 10-240 minutes")
    return datetime.combine(day, at, tz()), minutes


def booking_problem(start: datetime, end: datetime, current: datetime | None = None, profile=None) -> str | None:
    """Rules checked in code before any booking."""
    current = current or now()
    open_at, close_at = working_hours(profile)
    if start <= current:
        return "That time is in the past"
    if start.weekday() not in working_days(profile):
        return f"{DAY_NAMES[start.weekday()]} is not a working day"
    if start.time() < open_at or end.time() > close_at or end.date() != start.date():
        hours = profile.working_hours if profile is not None else settings.WORKING_HOURS
        return f"Outside working hours ({hours})"
    return None


def free_slots(day: date, busy: list[tuple[datetime, datetime]], minutes: int | None = None,
               current: datetime | None = None, profile=None,
               hours: tuple[time, time] | None = None) -> list[tuple[datetime, datetime]]:
    """Gaps of at least `minutes` inside working hours on `day`, not in the past."""
    minutes = minutes or (profile.meeting_minutes if profile is not None else settings.MEETING_MINUTES)
    if hours is None and day.weekday() not in working_days(profile):
        return []
    current = current or now()
    open_at, close_at = hours or working_hours(profile)
    cursor = datetime.combine(day, open_at, tz())
    end_of_day = datetime.combine(day, close_at, tz())
    if day == current.date() and current > cursor:  # round up to the next quarter hour
        cursor = current + timedelta(minutes=(15 - current.minute % 15) % 15)
        cursor = cursor.replace(second=0, microsecond=0)
    slots = []
    for b_start, b_end in sorted(busy):
        if b_start - cursor >= timedelta(minutes=minutes):
            slots.append((cursor, min(b_start, end_of_day)))
        cursor = max(cursor, b_end)
    if end_of_day - cursor >= timedelta(minutes=minutes):
        slots.append((cursor, end_of_day))
    return [(s, e) for s, e in slots if s < end_of_day]


def fmt_time(t: datetime) -> str:
    return t.strftime("%I:%M %p").lstrip("0").replace(":00 ", " ")


def fmt_day(d: date) -> str:
    return f"{DAY_NAMES[d.weekday()]} {d.day} {d.strftime('%b')}"


def fmt_slots(slots: list[tuple[datetime, datetime]]) -> str:
    return ", ".join(f"{fmt_time(s)}-{fmt_time(e)}" for s, e in slots) or "no free time"


def spoken_when(start: datetime) -> str:
    return f"{DAY_NAMES[start.weekday()]}, {start.day} {start.strftime('%B')} at {fmt_time(start)}"
