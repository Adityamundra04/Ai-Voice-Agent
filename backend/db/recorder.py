"""
Saves calls to the database in the background.

Sessions call `recorder.record(kind, **data)`, which only puts an item on a queue,
so a slow or missing database never delays a call. One worker writes the items in order.
If the database is unreachable at startup, recording is switched off with a warning
and calls work exactly as before.
"""

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.config import settings
from backend.db import base
from backend.db.models import (
    AuditLog,
    Booking,
    Call,
    CallCost,
    CallMetrics,
    CallTurn,
    MessageTaken,
    RelayMessage,
    User,
)

logger = logging.getLogger("ai_voice_agent.recorder")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CallRecorder:
    def __init__(self):
        self.enabled = False
        self.user_id: str | None = None
        self._sessionmaker: async_sessionmaker[AsyncSession] | None = None
        self._queue: asyncio.Queue | None = None
        self._task: asyncio.Task | None = None

    @property
    def sessionmaker(self):
        return self._sessionmaker

    async def start(self, sessionmaker: async_sessionmaker[AsyncSession] | None = None) -> None:
        try:
            self._sessionmaker = sessionmaker or base.get_sessionmaker()
            async with self._sessionmaker() as db:
                self.user_id = await self._ensure_owner(db)
                await db.commit()
        except Exception as exc:
            self.enabled = False
            logger.warning(
                "Database not available, calls will NOT be saved (%s). "
                "Start it with `docker compose up -d db` and run `alembic upgrade head`.",
                str(exc).splitlines()[0][:200],
            )
            return
        self._queue = asyncio.Queue()
        self._task = asyncio.create_task(self._worker())
        self.enabled = True
        logger.info("Saving calls to the database")

    async def stop(self) -> None:
        if self.enabled:
            try:
                await self.flush(timeout=5)
            except Exception:
                logger.warning("Some call records were not saved before shutdown")
        if self._task:
            self._task.cancel()
        self.enabled = False

    def record(self, kind: str, **data) -> None:
        """Queue a write. data may carry user_id (the call's owner); default = the .env owner."""
        if self.enabled and self._queue is not None:
            data.setdefault("at", utcnow())
            self._queue.put_nowait((kind, data))

    async def flush(self, timeout: float = 5) -> None:
        if self.enabled and self._queue is not None:
            await asyncio.wait_for(self._queue.join(), timeout)

    async def _ensure_owner(self, db: AsyncSession) -> str:
        """The first account is you (.env). Create it on first start; fill empty details from .env.
        Details changed in the dashboard are kept (the database wins over .env once set)."""
        user = (await db.execute(select(User).order_by(User.created_at).limit(1))).scalar_one_or_none()
        if user is None:
            user = User(name=settings.OWNER_NAME)
            db.add(user)
        if not user.name or user.name == "the owner":
            user.name = settings.OWNER_NAME
        user.phone = user.phone or settings.OWNER_PHONE or None
        user.whatsapp_number = user.whatsapp_number or settings.OWNER_WHATSAPP or None
        email = (settings.OWNER_EMAIL or settings.GMAIL_ADDRESS or "").strip().lower()
        if email and not user.email:
            taken = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
            if taken is None:
                user.email = email
        await db.flush()
        return user.id

    async def _worker(self) -> None:
        while True:
            kind, data = await self._queue.get()
            try:
                uid = data.pop("user_id", None) or self.user_id
                async with self._sessionmaker() as db:
                    await getattr(self, f"_on_{kind}")(db, uid, **data)
                    await db.commit()
            except Exception:
                logger.exception("Could not save %s", kind)
            finally:
                self._queue.task_done()

    # ---------------- writers ----------------
    async def _on_call_started(self, db, uid, call_id, code, source, at, caller_number=None, caller_name=None):
        db.add(Call(id=call_id, user_id=uid, provider_call_id=f"{source}:{code}", started_at=at,
                    caller_number=caller_number, caller_name=caller_name))

    async def _on_caller_name(self, db, uid, call_id, name, at):
        call = await db.get(Call, call_id)
        if call is not None and call.user_id == uid:
            call.caller_name = name[:120]

    async def _on_audit(self, db, uid, action, at, actor="system", details=None):
        db.add(AuditLog(user_id=uid, actor=str(actor)[:255], action=action[:60], details=details, at=at))

    async def _on_turn(self, db, uid, call_id, speaker, text, at, interrupted=False):
        db.add(CallTurn(call_id=call_id, user_id=uid, speaker=speaker, text=text,
                        started_at=at, interrupted=interrupted))

    async def _on_relay(self, db, uid, call_id, direction, channel, body, at, status="sent"):
        db.add(RelayMessage(call_id=call_id, user_id=uid, direction=direction,
                            channel=(channel or "none")[:40], body=body, status=status, sent_at=at))

    async def _on_message_taken(self, db, uid, call_id, message, at):
        db.add(MessageTaken(call_id=call_id, user_id=uid, message=message, created_at=at))

    async def _on_booking(self, db, uid, call_id, start, end, event_id, attendee, at):
        db.add(Booking(call_id=call_id, user_id=uid, calendar_event_id=event_id,
                       start=start, end=end, attendee_name=attendee, status="confirmed", created_at=at))

    async def _on_call_ended(self, db, uid, call_id, at, outcome, language, purpose, stages, barge_ins, usage, cost):
        call = await db.get(Call, call_id)
        if call is not None:
            call.ended_at, call.outcome, call.language, call.purpose = at, outcome, language, purpose
        db.add(CallMetrics(call_id=call_id, user_id=uid, stages=stages, barge_ins=barge_ins))
        db.add(CallCost(
            call_id=call_id, user_id=uid,
            asr_seconds=usage["stt_seconds"], llm_tokens=usage["llm_input_tokens"] + usage["llm_output_tokens"],
            tts_chars=usage["tts_chars"], telephony_minutes=0.0 if usage.get("browser") else usage["call_seconds"] / 60,
            messages=usage["messages"], total_inr=cost["total_inr"],
        ))


recorder = CallRecorder()
