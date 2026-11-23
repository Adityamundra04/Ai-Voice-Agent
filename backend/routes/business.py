"""
Business mode APIs.

    GET  /api/business                  business profile (any role)
    PUT  /api/business                  create/update (owner/admin); set mode=business in /api/settings to use it
    GET  /api/appointments?day=YYYY-MM-DD&days=7      (any role)
    GET  /api/appointments/slots?day=&service=        free start times
    POST /api/appointments  {service, day, time, customer_name, customer_phone?, notes?}   (any role)
    PATCH /api/appointments/{id}  {status: confirmed|cancelled|done}                        (any role)
    GET  /api/kb                         documents in the FAQ knowledge base
    POST /api/kb/upload  (multipart file: PDF, TXT, MD, CSV)   (owner/admin)
    POST /api/kb/text    {title, text}   typed FAQs            (owner/admin)
    DELETE /api/kb/{id}                                        (owner/admin)
    GET  /api/kb/search?q=               what the agent would read for a question
"""

import os
import re
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select

from backend.accounts.auth import Account, current_account, require
from backend.accounts.profile import invalidate, load_profile
from backend.business import kb, slots
from backend.config import settings
from backend.db.models import Appointment, BusinessProfile
from backend.db.recorder import recorder
from backend.pipeline.understanding import normalize_phone
from backend.tools import scheduling as sch

router = APIRouter()
HOURS = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")


class ServiceIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    minutes: int = Field(30, ge=5, le=480)
    price: str | None = Field(None, max_length=40)


class BusinessIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str | None = None
    address: str | None = Field(None, max_length=500)
    about: str | None = Field(None, max_length=2000)
    hours: dict[str, str] | None = None
    services: list[ServiceIn] = []
    fees_note: str | None = Field(None, max_length=1000)
    slot_capacity: int = Field(1, ge=1, le=50)
    booking_enabled: bool = True
    faq_enabled: bool = True
    staff_phone: str | None = None
    staff_whatsapp: str | None = None
    followup_enabled: bool = False
    followup_text: str | None = Field(None, max_length=600)


class AppointmentIn(BaseModel):
    service: str
    day: str
    time: str
    customer_name: str = Field(..., min_length=1, max_length=120)
    customer_phone: str | None = None
    notes: str | None = Field(None, max_length=1000)


class StatusIn(BaseModel):
    status: str


def _db():
    if not (recorder.enabled and recorder.sessionmaker):
        raise HTTPException(503, "Database not connected")
    return recorder.sessionmaker


def _get_user_id(account: Account = Depends(current_account)) -> str:
    """Get user_id from authenticated account only."""
    return account.user_id


async def _business(account: Account) -> dict:
    profile = await load_profile(account.user_id)
    if not profile.business:
        raise HTTPException(404, "Set up your business profile first")
    return profile.business


# ---------------- profile ----------------
@router.get("/api/business")
async def get_business(account: Account = Depends(current_account)):
    profile = await load_profile(account.user_id)
    return {"business": profile.business, "mode": profile.mode}


@router.put("/api/business")
async def put_business(body: BusinessIn, account: Account = Depends(require("admin"))):
    hours = {}
    for key, value in (body.hours or {}).items():
        key, value = key.lower()[:3], (value or "").replace(" ", "")
        if key not in slots.DAY_KEYS:
            raise HTTPException(400, f"Unknown day {key}")
        if value and value.lower() != "closed" and not HOURS.match(value):
            raise HTTPException(400, f"Hours for {key} must look like 10:00-19:00 or be empty (closed)")
        hours[key] = "" if value.lower() == "closed" else value
    for number in (body.staff_phone, *(body.staff_whatsapp or "").split(",")):
        if number and number.strip() and not normalize_phone(number):
            raise HTTPException(400, f"Not a valid phone number: {number}")
    data = body.model_dump()
    data["hours"] = hours or None
    data["services"] = [s.model_dump() for s in body.services]
    data["staff_phone"] = normalize_phone(body.staff_phone) if body.staff_phone else None
    async with _db()() as db:
        row = await db.get(BusinessProfile, account.user_id)
        if row is None:
            row = BusinessProfile(user_id=account.user_id, name=body.name)
            db.add(row)
        for key, value in data.items():
            setattr(row, key, value)
        await db.commit()
    invalidate(account.user_id)
    recorder.record("audit", user_id=account.user_id, action="business_profile_saved", actor=account.email or account.role)
    return await get_business(account)


# ---------------- appointments ----------------
def _range(day: str | None, days: int) -> tuple[datetime, datetime]:
    try:
        start_day = date.fromisoformat(day) if day else sch.now().date()
    except ValueError:
        raise HTTPException(400, "day must look like 2026-10-12")
    start = slots.utc(datetime.combine(start_day, time.min, sch.tz()))
    return start, start + timedelta(days=max(1, min(days, 62)))


@router.get("/api/appointments")
async def list_appointments(day: str | None = None, days: int = 7, account: Account = Depends(current_account)):
    start, end = _range(day, days)
    async with _db()() as db:
        rows = (await db.execute(select(Appointment).where(
            Appointment.user_id == account.user_id, Appointment.start >= start, Appointment.start < end)
            .order_by(Appointment.start))).scalars()
        return [slots.appointment_dict(a) for a in rows]


@router.get("/api/appointments/slots")
async def free_slots(day: str, service: str | None = None, account: Account = Depends(current_account)):
    biz = await _business(account)
    profile = await load_profile(account.user_id)
    d = sch.find_day(day) if not re.match(r"^\d{4}-\d{2}-\d{2}$", day) else date.fromisoformat(day)
    if d is None:
        raise HTTPException(400, "Unknown day")
    svc = slots.find_service(biz, service) or slots.Service("Appointment", profile.meeting_minutes)
    starts = slots.free_starts(biz, d, svc.minutes, await slots.booked_on(account.user_id, d), profile=profile)
    return {"day": d.isoformat(), "service": svc.name, "minutes": svc.minutes, "starts": [s.isoformat() for s in starts]}


@router.post("/api/appointments")
async def create_appointment(body: AppointmentIn, account: Account = Depends(current_account)):
    biz = await _business(account)
    profile = await load_profile(account.user_id)
    d = sch.find_day(body.day) if not re.match(r"^\d{4}-\d{2}-\d{2}$", body.day) else date.fromisoformat(body.day)
    at = sch.find_time(body.time)
    if d is None or at is None:
        raise HTTPException(400, "Give a day (2026-10-12 or 'kal') and a time (4pm or 16:30)")
    svc = slots.find_service(biz, body.service) or (slots.Service(body.service, profile.meeting_minutes)
                                                    if not slots.services(biz) else None)
    if svc is None:
        raise HTTPException(400, "Unknown service")
    try:
        appt = await slots.book(account.user_id, biz, datetime.combine(d, at, sch.tz()), svc, body.customer_name,
                                normalize_phone(body.customer_phone), notes=body.notes, profile=profile)
    except slots.BookingError as exc:
        raise HTTPException(409, str(exc))
    recorder.record("audit", user_id=account.user_id, action="appointment_created", actor=account.email or account.role,
                    details={"id": appt["id"]})
    return appt


@router.patch("/api/appointments/{appointment_id}")
async def update_appointment(appointment_id: str, body: StatusIn, account: Account = Depends(current_account)):
    if body.status not in ("confirmed", "cancelled", "done"):
        raise HTTPException(400, "status must be confirmed, cancelled or done")
    async with _db()() as db:
        appt = (await db.execute(select(Appointment).where(Appointment.id == appointment_id,
                                                           Appointment.user_id == account.user_id))).scalar_one_or_none()
        if appt is None:
            raise HTTPException(404, "Appointment not found")
        appt.status = body.status
        await db.commit()
        return slots.appointment_dict(appt)


# ---------------- FAQ knowledge base ----------------
class KBText(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    text: str = Field(..., min_length=20, max_length=200_000)


@router.get("/api/kb")
async def list_kb(account: Account = Depends(current_account)):
    _db()
    return await kb.list_documents(account.user_id)


@router.post("/api/kb/upload")
async def upload_kb(file: UploadFile = File(...), account: Account = Depends(current_account)):
    _db()
    data = await file.read(settings.KB_MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > settings.KB_MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {settings.KB_MAX_UPLOAD_MB} MB")

    # Save uploaded file to disk
    upload_dir = os.path.join(os.getcwd(), "kb_uploads")
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, file.filename or "upload.bin")
    with open(file_path, "wb") as f:
        f.write(data)

    try:
        doc = await kb.add_document_enhanced(account.user_id, file.filename or "upload.txt", data)
    except kb.KBError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"Ingestion failed: {exc}")

    recorder.record("audit", user_id=account.user_id, action="kb_uploaded", actor=account.email or account.role,
                    details={"filename": doc["filename"], "chunks": doc["chunks"], "file_path": file_path})
    return {
        "id": doc["id"],
        "filename": doc["filename"],
        "chars": doc["chars"],
        "chunks": doc["chunks"],
        "status": doc.get("status", "indexed"),
        "file_path": file_path,
    }


@router.post("/api/kb/text")
async def add_kb_text(body: KBText, account: Account = Depends(current_account)):
    _db()
    return await kb.add_document(account.user_id, body.title, body.text)


@router.get("/api/kb/{doc_id}/chunks")
async def get_kb_chunks(doc_id: str, account: Account = Depends(current_account)):
    _db()
    chunks = await kb.get_document_chunks(account.user_id, doc_id)
    return {"document_id": doc_id, "chunks": chunks}


@router.post("/api/kb/{doc_id}/reprocess")
async def reprocess_kb(doc_id: str, account: Account = Depends(current_account)):
    _db()
    try:
        return await kb.reprocess_document(account.user_id, doc_id)
    except kb.KBError as exc:
        raise HTTPException(404, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"Reprocess failed: {exc}")


@router.delete("/api/kb/{doc_id}")
async def delete_kb(doc_id: str, account: Account = Depends(current_account)):
    _db()
    if not await kb.delete_document(account.user_id, doc_id):
        raise HTTPException(404, "Document not found")
    return {"deleted": doc_id}


@router.get("/api/kb/search")
async def search_kb(q: str, account: Account = Depends(current_account)):
    _db()
    return {"query": q, "results": await kb.search(account.user_id, q)}


class KBAnswerRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    strategy: str = Field("hybrid_rrf", pattern="^(bm25_only|vector_only|hybrid_rrf)$")
    top_k: int = Field(8, ge=1, le=20)
    user_id: str


class KBAnswerResponse(BaseModel):
    answer: str
    citations: list[dict]
    retrieval_strategy: str
    retrieved_chunks_count: int
    confidence: float
    abstention_reason: str | None = None
    raw_retrieval_results: list[dict] = []


@router.post("/api/kb/answer")
async def answer_kb(body: KBAnswerRequest, account: Account = Depends(current_account)):
    _db()
    from backend.services.rag.generation import generate_grounded_answer

    # Use body.user_id (from frontend) for tenant isolation, falling back to account user_id
    user_id = body.user_id or account.user_id

    result = await generate_grounded_answer(
        user_id=user_id,
        query=body.query,
        strategy=body.strategy,
        top_k=body.top_k,
    )
    return result
