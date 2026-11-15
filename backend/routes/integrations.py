"""
Connect / disconnect integrations.

    GET    /api/integrations                       status of everything
    PUT    /api/integrations/google  {calendar_id, test?}
           Each account shares its Google Calendar with the platform's service account (shown here).
    DELETE /api/integrations/google
    PUT    /api/integrations/gmail   {address, app_password, test?}   app password stored encrypted
    DELETE /api/integrations/gmail
    POST   /api/integrations/phone   {provider, number}   agent number(s) that ring this account
    DELETE /api/integrations/phone/{id}
WhatsApp: the owner's WhatsApp number is set in /api/settings (owner_whatsapp).
"""

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from backend.accounts.auth import Account, current_account, require
from backend.accounts.crypto import encrypt
from backend.accounts.profile import invalidate, load_profile
from backend.config import settings
from backend.db.models import Integration, PhoneNumber
from backend.db.recorder import recorder
from backend.pipeline.understanding import normalize_phone
from backend.tools import scheduling as sch
from backend.tools.calendar import GoogleCalendar, load_service_account, service_account_email
from backend.tools.gmail import GmailClient

router = APIRouter(prefix="/api/integrations")


class GoogleIn(BaseModel):
    calendar_id: str
    test: bool = True


class GmailIn(BaseModel):
    address: str
    app_password: str
    test: bool = True


class PhoneIn(BaseModel):
    provider: str = "twilio"
    number: str


def _audit(account: Account, action: str, details: dict | None = None) -> None:
    recorder.record("audit", user_id=account.user_id, action=action, actor=account.email or account.role, details=details)


async def _save(account: Account, kind: str, config: dict, secret: dict | None = None) -> None:
    async with recorder.sessionmaker() as db:
        row = (await db.execute(select(Integration).where(Integration.user_id == account.user_id,
                                                          Integration.type == kind))).scalar_one_or_none()
        if row is None:
            row = Integration(user_id=account.user_id, type=kind)
            db.add(row)
        row.config = config
        row.encrypted_tokens = encrypt(secret) if secret else None
        await db.commit()
    invalidate(account.user_id)


async def _remove(account: Account, kind: str) -> bool:
    async with recorder.sessionmaker() as db:
        row = (await db.execute(select(Integration).where(Integration.user_id == account.user_id,
                                                          Integration.type == kind))).scalar_one_or_none()
        if row is None:
            return False
        await db.delete(row)
        await db.commit()
    invalidate(account.user_id)
    return True


@router.get("")
async def status(account: Account = Depends(current_account)):
    profile = await load_profile(account.user_id)
    async with recorder.sessionmaker() as db:
        numbers = (await db.execute(select(PhoneNumber).where(PhoneNumber.user_id == account.user_id))).scalars().all()
    sandbox = settings.TWILIO_WHATSAPP_FROM.removeprefix("whatsapp:")
    return {
        "google": {"connected": bool(profile.calendar_id), "calendar_id": profile.calendar_id,
                   "service_account_email": service_account_email(),
                   "from_env": profile.is_default and profile.calendar_id == settings.GOOGLE_CALENDAR_ID},
        "gmail": {"connected": bool(profile.gmail_address and profile.gmail_password), "address": profile.gmail_address},
        "whatsapp": {"number": profile.owner_whatsapp or None, "channel_ready": bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_WHATSAPP_FROM),
                     "sandbox_number": sandbox,
                     "how": f"Send your sandbox join code to {sandbox} on WhatsApp, then set your WhatsApp number in Settings."},
        "phone_numbers": [{"id": n.id, "provider": n.provider, "number": n.number} for n in numbers],
        "sms_followup_ready": bool(settings.TWILIO_SMS_FROM),
    }


@router.put("/google")
async def connect_google(body: GoogleIn, account: Account = Depends(require("admin"))):
    calendar_id = body.calendar_id.strip()
    if not calendar_id:
        raise HTTPException(400, "calendar_id is required (your Gmail address for your main calendar)")
    if body.test:
        sa = load_service_account(settings.GOOGLE_SERVICE_ACCOUNT_FILE)
        if not sa:
            raise HTTPException(503, "The server has no Google service account (GOOGLE_SERVICE_ACCOUNT_FILE)")
        start = sch.now()
        try:
            await GoogleCalendar(sa, calendar_id).busy(start, start + sch.timedelta(hours=1))
        except Exception as exc:
            raise HTTPException(400, f"Could not read the calendar. Share it with {sa.get('client_email')} "
                                     f"(Make changes to events). Details: {str(exc)[:200]}")
    await _save(account, "google", {"calendar_id": calendar_id})
    _audit(account, "google_connected")
    return await status(account)


@router.delete("/google")
async def disconnect_google(account: Account = Depends(require("admin"))):
    await _remove(account, "google")
    _audit(account, "google_disconnected")
    return await status(account)


@router.put("/gmail")
async def connect_gmail(body: GmailIn, account: Account = Depends(require("admin"))):
    address, password = body.address.strip().lower(), body.app_password.replace(" ", "")
    if "@" not in address or len(password) < 16:
        raise HTTPException(400, "Enter your Gmail address and the 16-letter app password")
    if body.test:
        try:
            await asyncio.wait_for(GmailClient(address, password).search(["test"], days=1, limit=1), 20)
        except Exception as exc:
            raise HTTPException(400, f"Gmail login failed (2-Step Verification on? app password right?): {str(exc)[:200]}")
    await _save(account, "gmail", {"address": address}, {"app_password": password})
    _audit(account, "gmail_connected")
    return await status(account)


@router.delete("/gmail")
async def disconnect_gmail(account: Account = Depends(require("admin"))):
    await _remove(account, "gmail")
    _audit(account, "gmail_disconnected")
    return await status(account)


@router.post("/phone")
async def add_phone(body: PhoneIn, account: Account = Depends(require("owner"))):
    number = normalize_phone(body.number)
    if not number or body.provider not in ("twilio", "exotel"):
        raise HTTPException(400, "Give a valid number and provider twilio or exotel")
    async with recorder.sessionmaker() as db:
        taken = (await db.execute(select(PhoneNumber).where(PhoneNumber.number == number))).scalar_one_or_none()
        if taken is not None:
            raise HTTPException(409, "This number is already connected to an account")
        db.add(PhoneNumber(user_id=account.user_id, provider=body.provider, number=number))
        await db.commit()
    _audit(account, "phone_added", {"number": number})
    return await status(account)


@router.delete("/phone/{number_id}")
async def remove_phone(number_id: str, account: Account = Depends(require("owner"))):
    async with recorder.sessionmaker() as db:
        row = (await db.execute(select(PhoneNumber).where(PhoneNumber.id == number_id,
                                                          PhoneNumber.user_id == account.user_id))).scalar_one_or_none()
        if row is None:
            raise HTTPException(404, "Number not found")
        await db.delete(row)
        await db.commit()
    _audit(account, "phone_removed")
    return await status(account)
