"""
Agent settings: who you are, how the agent behaves, which tools it may use.
    GET /api/settings   (any role)
    PUT /api/settings   (owner/admin) partial update; empty string clears a field back to the default
"""

import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.accounts.auth import Account, current_account, require
from backend.accounts.profile import TOOLS, invalidate, load_profile
from backend.db.models import AgentProfile, User
from backend.db.recorder import recorder
from backend.pipeline.understanding import normalize_phone

router = APIRouter(prefix="/api/settings")
HOURS = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")
DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}


class SettingsIn(BaseModel):
    owner_name: str | None = Field(None, max_length=120)
    owner_phone: str | None = None
    owner_whatsapp: str | None = None
    agent_name: str | None = Field(None, max_length=60)
    greeting: str | None = Field(None, max_length=600)
    rules: str | None = Field(None, max_length=2000)
    tone: str | None = Field(None, max_length=60)
    default_language: str | None = None
    mode: str | None = None
    relay_enabled: bool | None = None
    relay_timeout_s: int | None = Field(None, ge=10, le=120)
    rephrase: bool | None = None
    spam_check: bool | None = None
    vip_auto_transfer: bool | None = None
    max_call_s: int | None = Field(None, ge=60, le=1800)
    working_hours: str | None = None
    working_days: str | None = None
    meeting_minutes: int | None = Field(None, ge=10, le=240)
    tools: dict[str, bool] | None = None


def _check(body: SettingsIn) -> None:
    if body.default_language not in (None, "hi", "en"):
        raise HTTPException(400, "default_language must be hi or en")
    if body.mode not in (None, "personal", "business"):
        raise HTTPException(400, "mode must be personal or business")
    if body.working_hours and not HOURS.match(body.working_hours.replace(" ", "")):
        raise HTTPException(400, "working_hours must look like 10:00-19:00")
    if body.working_days and not {d.strip().lower()[:3] for d in body.working_days.split(",") if d.strip()} <= DAYS:
        raise HTTPException(400, "working_days must be like mon,tue,wed")
    if body.greeting and "ai" not in body.greeting.lower() and "एआई" not in body.greeting:
        # compliance: every call starts with an AI disclosure
        raise HTTPException(400, "The greeting must say the caller is talking to an AI assistant (include the word AI)")
    for number in (body.owner_phone, body.owner_whatsapp):
        if number and not normalize_phone(number):
            raise HTTPException(400, f"Not a valid phone number: {number}")
    if body.tools and not set(body.tools) <= set(TOOLS):
        raise HTTPException(400, f"Unknown tool; allowed: {', '.join(TOOLS)}")


@router.get("")
async def get_settings(account: Account = Depends(current_account)):
    profile = await load_profile(account.user_id)
    data = profile.public()
    data["role"] = account.role
    data["all_tools"] = list(TOOLS)
    return data


@router.put("")
async def put_settings(body: SettingsIn, account: Account = Depends(require("admin"))):
    _check(body)
    changes = body.model_dump(exclude_unset=True)
    async with recorder.sessionmaker() as db:
        user = await db.get(User, account.user_id)
        if user is None:
            raise HTTPException(404, "Account not found")
        ap = await db.get(AgentProfile, account.user_id)
        if ap is None:
            ap = AgentProfile(user_id=account.user_id, agent_name=(await load_profile(account.user_id)).agent_name)
            db.add(ap)
        for key, value in changes.items():
            if isinstance(value, str):
                value = value.strip() or None
            if key == "owner_name":
                user.name = value or user.name
            elif key == "owner_phone":
                user.phone = normalize_phone(value) if value else None
            elif key == "owner_whatsapp":
                user.whatsapp_number = normalize_phone(value) if value else None
            elif key == "tools":
                ap.tools = {**(ap.tools or {}), **(value or {})}
            elif key == "agent_name":
                ap.agent_name = value or ap.agent_name
            elif key == "mode":
                ap.mode = value or "personal"
            elif key in ("relay_timeout_s", "max_call_s") and value is None:
                continue
            else:
                setattr(ap, key, value)
        await db.commit()
    invalidate(account.user_id)
    recorder.record("audit", user_id=account.user_id, action="settings_changed", actor=account.email or account.role,
                    details={"fields": sorted(changes)})
    return await get_settings(account)
