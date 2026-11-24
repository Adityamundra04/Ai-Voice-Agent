"""
Admin Dashboard APIs.
Provides aggregated data for the admin dashboard.

    GET  /api/admin/stats           overall statistics
    GET  /api/admin/customers       customer listing
    GET  /api/admin/agents          AI agents listing
    GET  /api/admin/knowledge-bases knowledge base listing
    GET  /api/admin/activity        recent system activity
    GET  /api/admin/analytics       usage analytics
"""

from datetime import datetime, timedelta, timezone
from collections import Counter
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.accounts.auth import Account, require
from backend.db.base import get_session
from backend.db.models import (
    User, AgentProfile, BusinessProfile, KBDocument, KBChunk,
    Call, CallMetrics, CallCost, Appointment, AuditLog, Membership
)
from backend.db.recorder import recorder

router = APIRouter(prefix="/api/admin")


async def _require_admin(account: Account = Depends(require("admin"))) -> Account:
    """Require admin or owner role."""
    return account


@router.get("/stats")
async def admin_stats(account: Account = Depends(_require_admin), db: AsyncSession = Depends(get_session)):
    """Overall dashboard statistics."""
    # Total customers (users)
    total_customers = (await db.execute(select(func.count(User.id)))).scalar() or 0

    # Total AI agents (agent profiles)
    total_agents = (await db.execute(select(func.count(AgentProfile.user_id)))).scalar() or 0

    # Active knowledge bases (users with at least one KB document)
    kb_users = (await db.execute(
        select(func.count(func.distinct(KBDocument.user_id)))
    )).scalar() or 0

    # Total documents
    total_documents = (await db.execute(select(func.count(KBDocument.id)))).scalar() or 0

    # Total calls
    total_calls = (await db.execute(select(func.count(Call.id)))).scalar() or 0

    # System status - check if DB is connected
    system_status = "healthy" if recorder.enabled else "degraded"

    return {
        "total_customers": total_customers,
        "total_agents": total_agents,
        "active_knowledge_bases": kb_users,
        "total_documents": total_documents,
        "total_calls": total_calls,
        "system_status": system_status,
    }


@router.get("/customers")
async def admin_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    account: Account = Depends(_require_admin),
    db: AsyncSession = Depends(get_session),
):
    """Paginated customer listing."""
    offset = (page - 1) * page_size

    # Build query
    query = select(User).order_by(desc(User.created_at))
    if search:
        search_term = f"%{search.lower()}%"
        query = query.where(
            func.lower(User.name).like(search_term) |
            func.lower(User.email).like(search_term)
        )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Get paginated results
    query = query.offset(offset).limit(page_size)
    rows = (await db.execute(query)).scalars().all()

    # Enrich with agent count and KB status
    customers = []
    for user in rows:
        # Count agents
        agent_count = (await db.execute(
            select(func.count(AgentProfile.user_id)).where(AgentProfile.user_id == user.id)
        )).scalar() or 0

        # Check KB status
        kb_count = (await db.execute(
            select(func.count(KBDocument.id)).where(KBDocument.user_id == user.id)
        )).scalar() or 0

        # Call count
        call_count = (await db.execute(
            select(func.count(Call.id)).where(Call.user_id == user.id)
        )).scalar() or 0

        # Business profile
        biz = (await db.execute(
            select(BusinessProfile).where(BusinessProfile.user_id == user.id)
        )).scalar_one_or_none()

        customers.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "phone": user.phone,
            "whatsapp_number": user.whatsapp_number,
            "organization": biz.name if biz else None,
            "agent_count": agent_count,
            "kb_document_count": kb_count,
            "call_count": call_count,
            "status": "active" if agent_count > 0 else "inactive",
            "created_at": user.created_at.isoformat() if user.created_at else None,
        })

    return {
        "items": customers,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.get("/agents")
async def admin_agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    account: Account = Depends(_require_admin),
    db: AsyncSession = Depends(get_session),
):
    """Paginated AI agents listing."""
    offset = (page - 1) * page_size

    # Get total count
    total = (await db.execute(select(func.count(AgentProfile.user_id)))).scalar() or 0

    # Get paginated results with user info
    query = (
        select(AgentProfile, User)
        .join(User, AgentProfile.user_id == User.id)
        .order_by(desc(AgentProfile.created_at))
        .offset(offset)
        .limit(page_size)
    )
    rows = (await db.execute(query)).all()

    agents = []
    for agent, user in rows:
        # Get business info
        biz = (await db.execute(
            select(BusinessProfile).where(BusinessProfile.user_id == user.id)
        )).scalar_one_or_none()

        # Count KB documents
        kb_count = (await db.execute(
            select(func.count(KBDocument.id)).where(KBDocument.user_id == user.id)
        )).scalar() or 0

        # Call count
        call_count = (await db.execute(
            select(func.count(Call.id)).where(Call.user_id == user.id)
        )).scalar() or 0

        agents.append({
            "id": agent.user_id,
            "agent_name": agent.agent_name,
            "customer_name": user.name,
            "organization": biz.name if biz else user.name,
            "languages": agent.languages,
            "mode": agent.mode,
            "default_language": agent.default_language,
            "relay_enabled": agent.relay_enabled,
            "kb_document_count": kb_count,
            "call_count": call_count,
            "status": "active" if agent.mode == "business" else "personal",
            "created_at": agent.created_at.isoformat() if agent.created_at else None,
        })

    return {
        "items": agents,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.get("/knowledge-bases")
async def admin_knowledge_bases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    account: Account = Depends(_require_admin),
    db: AsyncSession = Depends(get_session),
):
    """Paginated knowledge base listing."""
    offset = (page - 1) * page_size

    # Get total count
    total = (await db.execute(select(func.count(KBDocument.id)))).scalar() or 0

    # Get paginated results with user info
    query = (
        select(KBDocument, User)
        .join(User, KBDocument.user_id == User.id)
        .order_by(desc(KBDocument.created_at))
        .offset(offset)
        .limit(page_size)
    )
    rows = (await db.execute(query)).all()

    kbs = []
    for doc, user in rows:
        # Count chunks
        chunk_count = (await db.execute(
            select(func.count(KBChunk.id)).where(KBChunk.document_id == doc.id)
        )).scalar() or 0

        # Business profile
        biz = (await db.execute(
            select(BusinessProfile).where(BusinessProfile.user_id == user.id)
        )).scalar_one_or_none()

        kbs.append({
            "id": doc.id,
            "filename": doc.filename,
            "organization": biz.name if biz else user.name,
            "customer_name": user.name,
            "chars": doc.chars,
            "chunks": doc.chunks,
            "indexed_chunks": chunk_count,
            "status": doc.status,
            "file_path": doc.file_path,
            "content_hash": doc.content_hash,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
        })

    return {
        "items": kbs,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.get("/activity")
async def admin_activity(
    limit: int = Query(50, ge=1, le=200),
    account: Account = Depends(_require_admin),
    db: AsyncSession = Depends(get_session),
):
    """Recent system activity from audit log."""
    rows = (await db.execute(
        select(AuditLog)
        .order_by(desc(AuditLog.at))
        .limit(limit)
    )).scalars().all()

    activities = []
    for log in rows:
        activities.append({
            "id": log.id,
            "action": log.action,
            "actor": log.actor,
            "details": log.details,
            "timestamp": log.at.isoformat() if log.at else None,
        })

    return {"items": activities}


@router.get("/analytics")
async def admin_analytics(
    days: int = Query(30, ge=1, le=365),
    account: Account = Depends(_require_admin),
    db: AsyncSession = Depends(get_session),
):
    """Usage analytics summary."""
    days = max(1, min(days, 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)

    # Calls per day
    call_rows = (await db.execute(
        select(
            func.date(Call.started_at).label("day"),
            func.count(Call.id).label("count")
        )
        .where(Call.started_at >= since)
        .group_by(func.date(Call.started_at))
        .order_by(func.date(Call.started_at))
    )).all()

    calls_per_day = [{"day": str(r.day), "calls": r.count} for r in call_rows]

    # Total calls
    total_calls = (await db.execute(
        select(func.count(Call.id)).where(Call.started_at >= since)
    )).scalar() or 0

    # Call outcomes
    outcome_rows = (await db.execute(
        select(Call.outcome, func.count(Call.id))
        .where(Call.started_at >= since)
        .group_by(Call.outcome)
    )).all()
    outcomes = {r[0] or "unknown": r[1] for r in outcome_rows}

    # Total minutes and cost
    cost_rows = (await db.execute(
        select(
            func.coalesce(func.sum(CallCost.total_inr), 0),
            func.coalesce(func.sum(CallCost.tts_chars), 0),
            func.coalesce(func.sum(CallCost.llm_tokens), 0),
        )
        .join(Call, CallCost.call_id == Call.id)
        .where(Call.started_at >= since)
    )).first()
    total_cost = float(cost_rows[0]) if cost_rows and cost_rows[0] else 0.0
    total_tts_chars = int(cost_rows[1]) if cost_rows and cost_rows[1] else 0
    total_llm_tokens = int(cost_rows[2]) if cost_rows and cost_rows[2] else 0

    # Total minutes from call duration
    duration_rows = (await db.execute(
        select(
            func.sum(
                func.extract('epoch', Call.ended_at - Call.started_at)
            )
        )
        .where(Call.started_at >= since, Call.ended_at.is_not(None))
    )).scalar()
    total_minutes = float(duration_rows) / 60 if duration_rows else 0.0

    # Customer growth (new users)
    new_customers = (await db.execute(
        select(func.count(User.id))
        .where(User.created_at >= since)
    )).scalar() or 0

    # Active agents (with business mode)
    active_agents = (await db.execute(
        select(func.count(AgentProfile.user_id))
        .where(AgentProfile.mode == "business")
    )).scalar() or 0

    # Documents uploaded
    docs_uploaded = (await db.execute(
        select(func.count(KBDocument.id))
        .where(KBDocument.created_at >= since)
    )).scalar() or 0

    return {
        "period_days": days,
        "total_calls": total_calls,
        "calls_per_day": calls_per_day,
        "outcomes": dict(outcomes),
        "total_minutes": round(total_minutes, 1),
        "total_cost_inr": round(total_cost, 2),
        "total_tts_chars": total_tts_chars,
        "total_llm_tokens": total_llm_tokens,
        "new_customers": new_customers,
        "active_agents": active_agents,
        "documents_uploaded": docs_uploaded,
        "cost_per_min_inr": round(total_cost / total_minutes, 2) if total_minutes else 0.0,
    }