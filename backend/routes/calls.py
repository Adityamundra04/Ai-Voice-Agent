"""
Saved calls, read back from the database.
    GET /api/calls            latest calls, newest first. Filters: q (words in transcript, purpose, caller),
                              outcome, caller, since, until (YYYY-MM-DD), limit, offset
    GET /api/calls/{call_id}  one call: transcript, WhatsApp messages, latency, cost
Every query is filtered by the logged-in account's user_id.
"""

from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.accounts.auth import Account, current_account
from backend.db.base import get_session
from backend.db.models import (
    Appointment,
    Call,
    CallCost,
    CallMetrics,
    CallTurn,
    MessageTaken,
    RelayMessage,
)
from backend.tools.scheduling import tz

router = APIRouter(prefix="/api/calls")


def _day(text: str | None, end: bool = False) -> datetime | None:
    if not text:
        return None
    try:
        d = date.fromisoformat(text)
    except ValueError:
        raise HTTPException(400, "Dates must look like 2026-10-11")
    return datetime.combine(d + timedelta(days=1) if end else d, time.min, tz()).astimezone(timezone.utc)


@router.get("")
async def list_calls(limit: int = 20, offset: int = 0, q: str | None = None, outcome: str | None = None,
                     caller: str | None = None, since: str | None = None, until: str | None = None,
                     account: Account = Depends(current_account), db: AsyncSession = Depends(get_session)):
    user_id = account.user_id
    turns = (select(CallTurn.call_id, func.count().label("n")).where(CallTurn.user_id == user_id)
             .group_by(CallTurn.call_id).subquery())
    query = (select(Call, turns.c.n, CallCost.total_inr)
             .outerjoin(turns, turns.c.call_id == Call.id)
             .outerjoin(CallCost, CallCost.call_id == Call.id)
             .where(Call.user_id == user_id))
    if outcome:
        query = query.where(Call.outcome == outcome)
    if caller:
        query = query.where(or_(Call.caller_number.contains(caller.strip()), Call.caller_name.ilike(f"%{caller.strip()}%")))
    if since:
        query = query.where(Call.started_at >= _day(since))
    if until:
        query = query.where(Call.started_at < _day(until, end=True))
    if q and q.strip():
        like = f"%{q.strip()}%"
        in_turns = select(CallTurn.call_id).where(CallTurn.user_id == user_id, CallTurn.text.ilike(like))
        query = query.where(or_(Call.purpose.ilike(like), Call.caller_name.ilike(like),
                                Call.caller_number.ilike(like), Call.id.in_(in_turns)))
    rows = (await db.execute(query.order_by(Call.started_at.desc()).offset(max(0, offset)).limit(min(limit, 100)))).all()
    return [
        {"id": c.id, "code": (c.provider_call_id or "").split(":")[-1], "source": (c.provider_call_id or "").split(":")[0],
         "started_at": c.started_at, "ended_at": c.ended_at, "outcome": c.outcome, "language": c.language,
         "purpose": c.purpose, "caller_number": c.caller_number, "caller_name": c.caller_name,
         "turns": n or 0, "cost_inr": cost}
        for c, n, cost in rows
    ]


@router.get("/{call_id}")
async def get_call(call_id: str, account: Account = Depends(current_account), db: AsyncSession = Depends(get_session)):
    user_id = account.user_id
    call = (await db.execute(select(Call).where(Call.id == call_id, Call.user_id == user_id))).scalar_one_or_none()
    if call is None:
        raise HTTPException(404, "Call not found")

    async def rows(model, order):
        q = select(model).where(model.call_id == call_id, model.user_id == user_id).order_by(order)
        return (await db.execute(q)).scalars().all()

    turns = await rows(CallTurn, CallTurn.id)
    relay = await rows(RelayMessage, RelayMessage.id)
    taken = await rows(MessageTaken, MessageTaken.id)
    appointments = await rows(Appointment, Appointment.start)
    metrics = await db.get(CallMetrics, call_id)
    cost = await db.get(CallCost, call_id)
    return {
        "id": call.id, "code": (call.provider_call_id or "").split(":")[-1], "started_at": call.started_at,
        "ended_at": call.ended_at, "outcome": call.outcome, "language": call.language, "purpose": call.purpose,
        "caller_number": call.caller_number, "caller_name": call.caller_name,
        "transcript": [{"speaker": t.speaker, "text": t.text, "at": t.started_at} for t in turns],
        "relay_messages": [{"direction": r.direction, "channel": r.channel, "body": r.body, "at": r.sent_at} for r in relay],
        "messages_taken": [m.message for m in taken],
        "appointments": [{"service": a.service, "start": a.start, "status": a.status} for a in appointments],
        "latency": metrics.stages if metrics else None,
        "barge_ins": metrics.barge_ins if metrics else 0,
        "cost": None if cost is None else {
            "total_inr": cost.total_inr, "stt_seconds": round(cost.asr_seconds, 1), "llm_tokens": cost.llm_tokens,
            "tts_chars": cost.tts_chars, "messages": cost.messages},
    }
