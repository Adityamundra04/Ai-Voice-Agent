"""Contacts, VIPs and blocked numbers, stored per owner in the database."""

from sqlalchemy import select

from backend.db.models import Contact
from backend.db.recorder import recorder
from backend.pipeline.understanding import normalize_phone


class ContactsUnavailable(RuntimeError):
    pass


def _maker():
    if not (recorder.enabled and recorder.sessionmaker and recorder.user_id):
        raise ContactsUnavailable("Database not connected, contacts are unavailable.")
    return recorder.sessionmaker


def _uid(user_id: str | None) -> str:
    return user_id or recorder.user_id


def as_dict(c: Contact) -> dict:
    return {"id": c.id, "name": c.name, "phone": c.phone, "email": c.email, "is_vip": c.is_vip, "is_blocked": c.is_blocked}


async def lookup(phone: str | None, user_id: str | None = None) -> dict | None:
    phone = normalize_phone(phone)
    if not phone:
        return None
    try:
        maker = _maker()
    except ContactsUnavailable:
        return None
    async with maker() as db:
        c = (await db.execute(select(Contact).where(Contact.user_id == _uid(user_id), Contact.phone == phone))).scalar_one_or_none()
        return as_dict(c) if c else None


async def upsert(phone: str, name: str | None = None, email: str | None = None,
                 vip: bool | None = None, blocked: bool | None = None, user_id: str | None = None) -> dict:
    number = normalize_phone(phone)
    if not number:
        raise ValueError("Not a valid phone number")
    async with _maker()() as db:
        uid = _uid(user_id)
        c = (await db.execute(select(Contact).where(Contact.user_id == uid, Contact.phone == number))).scalar_one_or_none()
        if c is None:
            c = Contact(user_id=uid, phone=number, name=name or number)
            db.add(c)
        if name:
            c.name = name
        if email is not None:
            c.email = email or None
        if vip is not None:
            c.is_vip = vip
        if blocked is not None:
            c.is_blocked = blocked
        await db.commit()
        return as_dict(c)


async def list_contacts(user_id: str | None = None) -> list[dict]:
    async with _maker()() as db:
        rows = (await db.execute(select(Contact).where(Contact.user_id == _uid(user_id)).order_by(Contact.name))).scalars()
        return [as_dict(c) for c in rows]


async def delete(contact_id: str, user_id: str | None = None) -> bool:
    async with _maker()() as db:
        c = (await db.execute(select(Contact).where(Contact.user_id == _uid(user_id), Contact.id == contact_id))).scalar_one_or_none()
        if c is None:
            return False
        await db.delete(c)
        await db.commit()
        return True
