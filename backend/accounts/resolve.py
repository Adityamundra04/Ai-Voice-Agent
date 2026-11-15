"""
Which account does something belong to? (multi-user routing)
  - a WhatsApp message  -> the owner whose WhatsApp number sent it
  - a phone call        -> the owner of the number that was called (phone_numbers table)
  - a browser test call -> the logged-in user
The .env owner is the fallback for the single-user setup.
"""

from sqlalchemy import select

from backend.accounts.profile import Profile, load_profile
from backend.config import settings
from backend.db.models import PhoneNumber, User
from backend.db.recorder import recorder
from backend.pipeline.understanding import normalize_phone


def _db_ready() -> bool:
    return bool(recorder.enabled and recorder.sessionmaker)


async def profile_for_whatsapp(sender: str) -> Profile | None:
    """Owner who sent a WhatsApp message, or None if the number belongs to nobody (ignored)."""
    number = normalize_phone(sender)
    if not number:
        return None
    if number == normalize_phone(settings.OWNER_WHATSAPP):
        return await load_profile(None)
    if not _db_ready():
        return None
    async with recorder.sessionmaker() as db:
        rows = (await db.execute(select(User.id, User.whatsapp_number).where(User.whatsapp_number.is_not(None)))).all()
    for user_id, stored in rows:
        if normalize_phone(stored) == number:
            return await load_profile(user_id)
    return None


async def profile_for_called_number(called: str | None) -> Profile:
    """Owner of the agent number that was called; the .env owner if the number is not registered."""
    number = normalize_phone(called)
    if number and _db_ready():
        async with recorder.sessionmaker() as db:
            rows = (await db.execute(select(PhoneNumber.user_id, PhoneNumber.number))).all()
        for user_id, stored in rows:
            if normalize_phone(stored) == number:
                return await load_profile(user_id)
    return await load_profile(None)
