"""
Per-user agent profile.

A Profile is everything a call needs to know about its owner: names, numbers, language, relay rules,
working hours, enabled tools, connected calendar/Gmail, business details. It is built from:
  1. .env defaults (settings), then
  2. the owner's rows in the database (users, agent_profiles, integrations, business_profiles).
The first account (you, from .env) keeps working with no database rows at all.
"""

import time
from dataclasses import dataclass, field, replace

from backend.config import settings

TOOLS = ("calendar", "gmail", "contacts", "spam_check", "transfer", "booking", "faq", "followup")


@dataclass
class Profile:
    user_id: str | None = None
    owner_name: str = "the owner"
    agent_name: str = "Riya"
    owner_phone: str = ""
    owner_whatsapp: str = ""
    owner_email: str = ""
    default_language: str = "hi"
    languages: str = "hi,en"
    greeting: str | None = None
    rules: str | None = None
    tone: str | None = None
    mode: str = "personal"  # personal | business
    relay_enabled: bool = True
    relay_timeout_s: float = 30
    rephrase: bool = True
    spam_check: bool = True
    vip_auto_transfer: bool = False
    max_call_s: int = 300
    working_hours: str = "10:00-19:00"
    working_days: str = "mon,tue,wed,thu,fri,sat"
    meeting_minutes: int = 30
    timezone: str = "Asia/Kolkata"
    tools: dict = field(default_factory=lambda: dict.fromkeys(TOOLS, True))
    calendar_id: str | None = None
    gmail_address: str | None = None
    gmail_password: str | None = field(default=None, repr=False)
    business: dict | None = None  # business_profiles row as a dict (mode == "business")
    is_default: bool = False  # the .env owner

    @classmethod
    def from_settings(cls, user_id: str | None = None) -> "Profile":
        return cls(
            user_id=user_id, owner_name=settings.OWNER_NAME, agent_name=settings.AGENT_NAME,
            owner_phone=settings.OWNER_PHONE, owner_whatsapp=settings.OWNER_WHATSAPP,
            owner_email=settings.OWNER_EMAIL or settings.GMAIL_ADDRESS,
            default_language=settings.DEFAULT_LANGUAGE, relay_enabled=settings.RELAY_ENABLED,
            relay_timeout_s=settings.RELAY_TIMEOUT_SECS, rephrase=settings.RELAY_REPHRASE,
            spam_check=settings.SPAM_CHECK, vip_auto_transfer=settings.VIP_AUTO_TRANSFER,
            max_call_s=settings.MAX_CALL_SECS, working_hours=settings.WORKING_HOURS,
            working_days=settings.WORKING_DAYS, meeting_minutes=settings.MEETING_MINUTES,
            timezone=settings.OWNER_TIMEZONE, calendar_id=settings.GOOGLE_CALENDAR_ID or None,
            gmail_address=settings.GMAIL_ADDRESS or None, gmail_password=settings.GMAIL_APP_PASSWORD or None,
            is_default=True,
        )

    @classmethod
    def blank(cls, user_id: str) -> "Profile":
        """A new account: platform defaults, nothing personal from .env."""
        base = cls.from_settings(user_id)
        return replace(base, owner_name="the owner", owner_phone="", owner_whatsapp="", owner_email="",
                       calendar_id=None, gmail_address=None, gmail_password=None, is_default=False)

    def tool(self, name: str) -> bool:
        return bool(self.tools.get(name, True))

    @property
    def business_mode(self) -> bool:
        return self.mode == "business" and self.business is not None

    def public(self) -> dict:
        """Safe to show in the dashboard (no secrets)."""
        data = {k: v for k, v in self.__dict__.items() if k not in ("gmail_password", "business")}
        data["gmail_connected"] = bool(self.gmail_address and self.gmail_password)
        return data


_cache: dict[str, tuple[float, Profile]] = {}
CACHE_SECS = 30


def invalidate(user_id: str | None = None) -> None:
    if user_id is None:
        _cache.clear()
    else:
        _cache.pop(user_id, None)


async def load_profile(user_id: str | None) -> Profile:
    """Profile for a user id (None = the .env owner). Never raises: falls back to .env defaults."""
    from backend.db.recorder import recorder

    default_id = recorder.user_id
    uid = user_id or default_id
    if uid is None or not (recorder.enabled and recorder.sessionmaker):
        return Profile.from_settings(uid)
    hit = _cache.get(uid)
    if hit and time.monotonic() - hit[0] < CACHE_SECS:
        return hit[1]
    try:
        async with recorder.sessionmaker() as db:
            profile = await build_profile(db, uid, is_default=uid == default_id)
    except Exception:
        import logging

        logging.getLogger("ai_voice_agent.profile").exception("Could not load profile %s", uid)
        return Profile.from_settings(uid) if uid == default_id else Profile.blank(uid)
    _cache[uid] = (time.monotonic(), profile)
    return profile


async def build_profile(db, user_id: str, is_default: bool) -> Profile:
    from sqlalchemy import select

    from backend.accounts.crypto import decrypt
    from backend.db.models import AgentProfile, BusinessProfile, Integration, User

    p = Profile.from_settings(user_id) if is_default else Profile.blank(user_id)
    user = await db.get(User, user_id)
    if user is not None:
        p.owner_name = user.name or p.owner_name
        p.owner_phone = user.phone or p.owner_phone
        p.owner_whatsapp = user.whatsapp_number or p.owner_whatsapp
        p.owner_email = user.email or p.owner_email
    ap = await db.get(AgentProfile, user_id)
    if ap is not None:
        p.agent_name = ap.agent_name or p.agent_name
        p.greeting, p.rules, p.tone = ap.greeting, ap.rules, ap.tone
        p.languages = ap.languages or p.languages
        p.mode = ap.mode or "personal"
        p.relay_timeout_s = ap.relay_timeout_s or p.relay_timeout_s
        p.max_call_s = ap.max_call_s or p.max_call_s
        if isinstance(ap.working_hours, str) and ap.working_hours:
            p.working_hours = ap.working_hours
        for name in ("default_language", "relay_enabled", "rephrase", "spam_check", "vip_auto_transfer",
                     "working_days", "meeting_minutes"):
            value = getattr(ap, name)
            if value is not None:
                setattr(p, name, value)
        if ap.tools:
            p.tools = {**p.tools, **ap.tools}
    for integ in (await db.execute(select(Integration).where(Integration.user_id == user_id))).scalars():
        config = integ.config or {}
        if integ.type == "google" and config.get("calendar_id"):
            p.calendar_id = config["calendar_id"]
        elif integ.type == "gmail":
            secret = decrypt(integ.encrypted_tokens)
            if config.get("address") and secret.get("app_password"):
                p.gmail_address, p.gmail_password = config["address"], secret["app_password"]
    biz = await db.get(BusinessProfile, user_id)
    if biz is not None:
        p.business = {c.name: getattr(biz, c.name) for c in BusinessProfile.__table__.columns}
    return p
