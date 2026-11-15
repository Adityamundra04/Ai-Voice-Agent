"""
Contacts API for the dashboard.
    GET    /api/contacts         list
    POST   /api/contacts         add or update {phone, name?, email?, is_vip?, is_blocked?}
    DELETE /api/contacts/{id}
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.accounts.auth import Account, current_account, require
from backend.tools import contacts

router = APIRouter(prefix="/api/contacts")


class ContactIn(BaseModel):
    phone: str
    name: str | None = None
    email: str | None = None
    is_vip: bool | None = None
    is_blocked: bool | None = None


def _guard(exc: Exception):
    if isinstance(exc, contacts.ContactsUnavailable):
        raise HTTPException(503, str(exc))
    raise HTTPException(400, str(exc))


@router.get("")
async def list_all(account: Account = Depends(current_account)):
    try:
        return await contacts.list_contacts(user_id=account.user_id)
    except Exception as exc:
        _guard(exc)


@router.post("")
async def save(body: ContactIn, account: Account = Depends(require("admin"))):
    try:
        return await contacts.upsert(body.phone, name=body.name, email=body.email, vip=body.is_vip,
                                     blocked=body.is_blocked, user_id=account.user_id)
    except Exception as exc:
        _guard(exc)


@router.delete("/{contact_id}")
async def remove(contact_id: str, account: Account = Depends(require("admin"))):
    try:
        if not await contacts.delete(contact_id, user_id=account.user_id):
            raise HTTPException(404, "Contact not found")
        return {"deleted": contact_id}
    except HTTPException:
        raise
    except Exception as exc:
        _guard(exc)
