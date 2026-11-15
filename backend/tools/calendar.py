"""
Google Calendar through a service account. No OAuth screen, nothing expires.

Setup (once): create a service account in Google Cloud, enable the Calendar API, download its
JSON key, then in Google Calendar share your calendar with the service account's email
("Make changes to events"). Set GOOGLE_SERVICE_ACCOUNT_FILE and GOOGLE_CALENDAR_ID in .env.
The service account can only see calendars you shared with it.
"""

import logging
from datetime import datetime
from urllib.parse import quote

from backend.config import settings
from backend.services.google_auth import (  # noqa: F401
    ServiceAccountAuth,
    load_service_account,
    signed_jwt,
)
from backend.services.llm import get_http_client

logger = logging.getLogger("ai_voice_agent.calendar")

SCOPE = "https://www.googleapis.com/auth/calendar"
API = "https://www.googleapis.com/calendar/v3"


class CalendarError(RuntimeError):
    pass


class GoogleCalendar:
    def __init__(self, service_account: dict, calendar_id: str):
        self.auth = ServiceAccountAuth(service_account, SCOPE)
        self.calendar_id = calendar_id

    @classmethod
    def from_settings(cls) -> "GoogleCalendar | None":
        if not (settings.GOOGLE_SERVICE_ACCOUNT_FILE and settings.GOOGLE_CALENDAR_ID):
            return None
        sa = load_service_account(settings.GOOGLE_SERVICE_ACCOUNT_FILE)
        return cls(sa, settings.GOOGLE_CALENDAR_ID) if sa else None

    async def _call(self, method: str, url: str, body: dict) -> dict:
        headers = {"Authorization": f"Bearer {await self.auth.token()}"}
        r = await get_http_client().request(method, url, json=body, headers=headers)
        if r.status_code >= 300:
            raise CalendarError(f"Google Calendar error {r.status_code}: {r.text[:300]}")
        return r.json()

    async def busy(self, start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
        data = await self._call("POST", f"{API}/freeBusy", {
            "timeMin": start.isoformat(), "timeMax": end.isoformat(),
            "timeZone": settings.OWNER_TIMEZONE, "items": [{"id": self.calendar_id}]})
        cal = data.get("calendars", {}).get(self.calendar_id, {})
        if cal.get("errors"):
            raise CalendarError(f"Calendar not shared with the service account? {cal['errors']}")
        return [(datetime.fromisoformat(b["start"].replace("Z", "+00:00")).astimezone(start.tzinfo),
                 datetime.fromisoformat(b["end"].replace("Z", "+00:00")).astimezone(start.tzinfo))
                for b in cal.get("busy", [])]

    async def create_event(self, start: datetime, end: datetime, summary: str, description: str = "") -> dict:
        return await self._call("POST", f"{API}/calendars/{quote(self.calendar_id)}/events", {
            "summary": summary, "description": description,
            "start": {"dateTime": start.isoformat(), "timeZone": settings.OWNER_TIMEZONE},
            "end": {"dateTime": end.isoformat(), "timeZone": settings.OWNER_TIMEZONE},
            "reminders": {"useDefault": True}})


_calendar: GoogleCalendar | None = None
_loaded = False


def get_calendar() -> GoogleCalendar | None:
    global _calendar, _loaded
    if not _loaded:
        _calendar, _loaded = GoogleCalendar.from_settings(), True
    return _calendar


_by_id: dict[str, GoogleCalendar] = {}


def calendar_for(profile) -> GoogleCalendar | None:
    """The calendar of the call's owner. Every account shares its calendar with the same service account."""
    if profile is None:
        return get_calendar()
    if not profile.tool("calendar") or not profile.calendar_id:
        return None
    if profile.is_default and profile.calendar_id == settings.GOOGLE_CALENDAR_ID:
        return get_calendar()
    if profile.calendar_id not in _by_id:
        sa = load_service_account(settings.GOOGLE_SERVICE_ACCOUNT_FILE) if settings.GOOGLE_SERVICE_ACCOUNT_FILE else None
        if not sa:
            return None
        _by_id[profile.calendar_id] = GoogleCalendar(sa, profile.calendar_id)
    return _by_id[profile.calendar_id]


def service_account_email() -> str | None:
    """The email owners share their calendar with (shown in the dashboard)."""
    sa = load_service_account(settings.GOOGLE_SERVICE_ACCOUNT_FILE) if settings.GOOGLE_SERVICE_ACCOUNT_FILE else None
    return sa.get("client_email") if sa else None
