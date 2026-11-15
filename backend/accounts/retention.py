"""
Data retention (DPDP Act): transcripts and WhatsApp relay texts older than
TRANSCRIPT_RETENTION_DAYS are deleted once a day. Call rows, costs and metrics stay (no content).
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, update

from backend.config import settings
from backend.db.models import Call, CallTurn, MessageTaken, RelayMessage
from backend.db.recorder import recorder

logger = logging.getLogger("ai_voice_agent.retention")


async def purge_once(now: datetime | None = None) -> int:
    if not (recorder.enabled and recorder.sessionmaker) or settings.TRANSCRIPT_RETENTION_DAYS <= 0:
        return 0
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=settings.TRANSCRIPT_RETENTION_DAYS)
    async with recorder.sessionmaker() as db:
        n = (await db.execute(delete(CallTurn).where(CallTurn.started_at < cutoff))).rowcount or 0
        n += (await db.execute(delete(RelayMessage).where(RelayMessage.sent_at < cutoff))).rowcount or 0
        n += (await db.execute(delete(MessageTaken).where(MessageTaken.created_at < cutoff))).rowcount or 0
        await db.execute(update(Call).where(Call.started_at < cutoff).values(purpose=None))
        await db.commit()
    if n:
        logger.info("Retention: deleted %d transcript rows older than %d days", n, settings.TRANSCRIPT_RETENTION_DAYS)
    return n


async def run_forever() -> None:
    while True:
        try:
            await purge_once()
        except Exception:
            logger.exception("Retention job failed")
        await asyncio.sleep(24 * 3600)
