"""
Conversation Event Service
Records and retrieves unified conversation events for call history.
"""
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models import ConversationEvent
from backend.db.recorder import recorder

logger = logging.getLogger("ai_voice_agent.conversation")


async def record_conversation_event(
    call_id: str,
    user_id: str,
    event_type: str,
    speaker: str,
    message: str,
    source: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    delivery_status: str = "pending",
) -> ConversationEvent:
    """
    Record a conversation event to the database.
    
    Args:
        call_id: Unique call identifier
        user_id: Owner/user ID for tenant isolation
        event_type: Type of event (transcript, agent_response, owner_reply, system_event, rag_status, etc.)
        speaker: Who spoke (caller, agent, owner, system)
        message: The message content
        source: Source of the message (rag, relay, llm, calendar, etc.)
        metadata: Additional metadata as JSON
        delivery_status: Delivery status (pending, delivered, failed)
    
    Returns:
        The created ConversationEvent
    """
    if not recorder.enabled or not recorder.sessionmaker:
        logger.warning("Database not available, skipping conversation event recording")
        return None
    
    try:
        async with recorder.sessionmaker() as db:
            event = ConversationEvent(
                call_id=call_id,
                user_id=user_id,
                event_type=event_type,
                speaker=speaker,
                message=message,
                source=source,
                event_metadata=metadata,
                delivery_status=delivery_status,
            )
            db.add(event)
            await db.commit()
            await db.refresh(event)
            return event
    except Exception as exc:
        logger.exception("Failed to record conversation event: %s", exc)
        return None


async def get_call_conversation_history(
    call_id: str,
    user_id: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """
    Retrieve conversation history for a call.
    
    Args:
        call_id: Call identifier
        user_id: Optional user ID for tenant isolation
        limit: Maximum number of events to return
    
    Returns:
        List of conversation events ordered by timestamp
    """
    if not recorder.enabled or not recorder.sessionmaker:
        return []
    
    try:
        async with recorder.sessionmaker() as db:
            query = select(ConversationEvent).where(ConversationEvent.call_id == call_id)
            if user_id:
                query = query.where(ConversationEvent.user_id == user_id)
            query = query.order_by(ConversationEvent.timestamp.asc()).limit(limit)
            
            rows = (await db.execute(query)).scalars().all()
            
            return [{
                "id": row.id,
                "call_id": row.call_id,
                "event_type": row.event_type,
                "speaker": row.speaker,
                "message": row.message,
                "timestamp": row.timestamp.isoformat() if row.timestamp else None,
                "delivery_status": row.delivery_status,
                "source": row.source,
                "metadata": row.event_metadata,
            } for row in rows]
    except Exception as exc:
        logger.exception("Failed to retrieve conversation history: %s", exc)
        return []


async def update_event_delivery_status(
    event_id: int,
    status: str,
) -> bool:
    """Update the delivery status of a conversation event."""
    if not recorder.enabled or not recorder.sessionmaker:
        return False
    
    try:
        async with recorder.sessionmaker() as db:
            event = await db.get(ConversationEvent, event_id)
            if event:
                event.delivery_status = status
                await db.commit()
                return True
            return False
    except Exception as exc:
        logger.exception("Failed to update event delivery status: %s", exc)
        return False