from datetime import date, datetime, time, timedelta

import pytest

from backend.tools import scheduling as sch

# Wednesday 7 Oct 2026, 11:10 in Asia/Kolkata
NOW = datetime(2026, 10, 7, 11, 10, tzinfo=sch.tz())
TODAY = NOW.date()


def at(day, hh, mm=0):
    return datetime.combine(day, time(hh, mm), sch.tz())


@pytest.mark.parametrize("text,expected", [
    ("kya woh kal free hain?", TODAY + timedelta(days=1)),
    ("कल शाम को मिल सकते हैं?", TODAY + timedelta(days=1)),
    ("parso milte hain", TODAY + timedelta(days=2)),
    ("aaj ho sakta hai?", TODAY),
    ("Can we meet on Friday?", date(2026, 10, 9)),
    ("गुरुवार को", date(2026, 10, 8)),
    ("12/10 ko", date(2026, 10, 12)),
    ("2026-11-03", date(2026, 11, 3)),
    ("main Ravi bol raha hoon", None),
    ("sun lo bhai", None),
])
def test_find_day(text, expected):
    assert sch.find_day(text, TODAY) == expected


@pytest.mark.parametrize("text,expected", [
    ("4pm", time(16, 0)), ("4:30 pm", time(16, 30)), ("16:45", time(16, 45)),
    ("11am", time(11, 0)), ("4 baje", time(16, 0)), ("shaam 6 baje", time(18, 0)),
    ("10 baje", time(10, 0)), ("शाम 5 बजे", time(17, 0)), ("no time here", None),
])
def test_find_time(text, expected):
    assert sch.find_time(text) == expected


def test_parse_booking_and_rules():
    start, minutes = sch.parse_booking("kal 4pm 45", TODAY)
    assert start == at(TODAY + timedelta(days=1), 16) and minutes == 45
    assert sch.parse_booking("thu 16:30", TODAY) == (at(date(2026, 10, 8), 16, 30), 30)
    with pytest.raises(ValueError):
        sch.parse_booking("kal", TODAY)
    assert "past" in sch.booking_problem(at(TODAY, 9), at(TODAY, 9, 30), NOW)
    assert "working hours" in sch.booking_problem(at(TODAY, 20), at(TODAY, 20, 30), NOW)
    sunday = date(2026, 10, 11)
    assert "not a working day" in sch.booking_problem(at(sunday, 12), at(sunday, 12, 30), NOW)
    assert sch.booking_problem(at(TODAY, 15), at(TODAY, 15, 30), NOW) is None


def test_free_slots_skip_busy_time_and_the_past():
    busy = [(at(TODAY, 12), at(TODAY, 13)), (at(TODAY, 15), at(TODAY, 18, 45))]
    slots = sch.free_slots(TODAY, busy, 30, NOW)
    assert slots == [(at(TODAY, 11, 15), at(TODAY, 12)), (at(TODAY, 13), at(TODAY, 15))]
    assert sch.fmt_slots(slots) == "11:15 AM-12 PM, 1 PM-3 PM"
    assert sch.free_slots(date(2026, 10, 11), [], 30, NOW) == []  # Sunday off
