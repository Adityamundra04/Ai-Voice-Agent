"""
Your data (DPDP Act: notice, export, erasure) and your team.

    GET    /api/account/export          everything stored for this account, as JSON (owner)
    DELETE /api/account   {confirm: "DELETE"}   erase all of it (owner). The .env owner starts fresh.
    GET    /api/account/audit           recent settings changes, logins, deletions (owner/admin)
    GET    /api/team                    staff who can log in to this account
    POST   /api/team  {email, name?, role: staff|admin}   (owner/admin)
    DELETE /api/team/{id}
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select

from backend.accounts.auth import Account, require
from backend.accounts.profile import invalidate
from backend.db import models as m
from backend.db.recorder import recorder

router = APIRouter()

# every table with a user_id column (children first, so foreign keys are happy)
USER_TABLES = [m.KBChunk, m.KBDocument, m.Appointment, m.CallTurn, m.RelayMessage, m.MessageTaken, m.Booking,
               m.CallMetrics, m.CallCost, m.Call, m.Contact, m.Integration, m.PhoneNumber, m.AgentProfile,
               m.BusinessProfile, m.AuditLog]
SECRET_COLUMNS = {"encrypted_tokens", "code_hash"}


def _row(obj) -> dict:
    out = {}
    for col in obj.__table__.columns:
        if col.name in SECRET_COLUMNS:
            continue
        value = getattr(obj, col.name)
        out[col.name] = value.isoformat() if hasattr(value, "isoformat") else value
    return out


class DeleteIn(BaseModel):
    confirm: str


class MemberIn(BaseModel):
    email: str
    name: str | None = None
    role: str = "staff"


@router.get("/api/account/export")
async def export(account: Account = Depends(require("owner"))):
    data: dict = {}
    async with recorder.sessionmaker() as db:
        user = await db.get(m.User, account.user_id)
        data["user"] = _row(user) if user else None
        for model in USER_TABLES:
            rows = (await db.execute(select(model).where(model.user_id == account.user_id))).scalars().all()
            data[model.__tablename__] = [_row(r) for r in rows]
        members = (await db.execute(select(m.Membership).where(m.Membership.business_id == account.user_id))).scalars()
        data["memberships"] = [_row(r) for r in members]
    recorder.record("audit", user_id=account.user_id, action="data_exported", actor=account.email or "owner")
    return data


@router.delete("/api/account")
async def erase(body: DeleteIn, account: Account = Depends(require("owner"))):
    if body.confirm != "DELETE":
        raise HTTPException(400, 'Send {"confirm": "DELETE"} to erase all data for this account')
    await recorder.flush()
    async with recorder.sessionmaker() as db:
        user = await db.get(m.User, account.user_id)
        email = user.email if user else None
        for model in USER_TABLES:
            await db.execute(delete(model).where(model.user_id == account.user_id))
        await db.execute(delete(m.Membership).where(m.Membership.business_id == account.user_id))
        if email:
            await db.execute(delete(m.LoginCode).where(m.LoginCode.email == email))
        if user is not None:
            await db.delete(user)
        await db.commit()
    invalidate(account.user_id)
    if account.user_id == recorder.user_id:  # the .env owner: start again with an empty account
        async with recorder.sessionmaker() as db:
            recorder.user_id = await recorder._ensure_owner(db)
            await db.commit()
    return {"deleted": True}


@router.get("/api/account/audit")
async def audit(limit: int = 50, account: Account = Depends(require("admin"))):
    async with recorder.sessionmaker() as db:
        rows = (await db.execute(select(m.AuditLog).where(m.AuditLog.user_id == account.user_id)
                                 .order_by(m.AuditLog.id.desc()).limit(min(limit, 200)))).scalars()
        return [_row(r) for r in rows]


@router.get("/api/team")
async def team(account: Account = Depends(require("staff"))):
    async with recorder.sessionmaker() as db:
        rows = (await db.execute(select(m.Membership).where(m.Membership.business_id == account.user_id)
                                 .order_by(m.Membership.created_at))).scalars()
        return [{"id": r.id, "email": r.email, "name": r.name, "role": r.role} for r in rows]


@router.post("/api/team")
async def add_member(body: MemberIn, account: Account = Depends(require("admin"))):
    email = body.email.strip().lower()
    if "@" not in email or body.role not in ("staff", "admin"):
        raise HTTPException(400, "Give a valid email and role staff or admin")
    if body.role == "admin" and account.role != "owner":
        raise HTTPException(403, "Only the owner can add admins")
    async with recorder.sessionmaker() as db:
        exists = (await db.execute(select(m.Membership).where(m.Membership.business_id == account.user_id,
                                                              m.Membership.email == email))).scalar_one_or_none()
        if exists is not None:
            exists.role, exists.name = body.role, body.name or exists.name
        else:
            db.add(m.Membership(business_id=account.user_id, email=email, name=body.name, role=body.role))
        await db.commit()
    recorder.record("audit", user_id=account.user_id, action="team_member_added", actor=account.email or account.role,
                    details={"email": email, "role": body.role})
    return await team(account)


@router.delete("/api/team/{member_id}")
async def remove_member(member_id: str, account: Account = Depends(require("admin"))):
    async with recorder.sessionmaker() as db:
        row = (await db.execute(select(m.Membership).where(m.Membership.id == member_id,
                                                           m.Membership.business_id == account.user_id))).scalar_one_or_none()
        if row is None:
            raise HTTPException(404, "Member not found")
        await db.delete(row)
        await db.commit()
    recorder.record("audit", user_id=account.user_id, action="team_member_removed", actor=account.email or account.role)
    return await team(account)
