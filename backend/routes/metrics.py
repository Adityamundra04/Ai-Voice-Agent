"""
Metrics page data: calls per day, outcomes, latency p50/p95, cost per minute.
    GET /api/metrics?days=30
"""

import statistics
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.accounts.auth import Account, current_account
from backend.config import settings
from backend.db.base import get_session
from backend.db.models import Call, CallCost, CallMetrics
from backend.tools.scheduling import tz

router = APIRouter(prefix="/api/metrics")
STAGES = ("first_audio", "stt", "llm_ttft", "tts")


def summarize(rows, days: int, today=None) -> dict:
    """rows: (Call, CallMetrics | None, CallCost | None). Pure function (tested without a database)."""
    today = today or datetime.now(tz()).date()
    per_day = Counter()
    outcomes = Counter()
    seconds = cost = 0.0
    barge = 0
    stage_p50: dict[str, list[float]] = {s: [] for s in STAGES}
    stage_p95: dict[str, list[float]] = {s: [] for s in STAGES}
    for call, metrics, call_cost in rows:
        started = call.started_at if call.started_at.tzinfo else call.started_at.replace(tzinfo=timezone.utc)
        per_day[started.astimezone(tz()).date().isoformat()] += 1
        outcomes[call.outcome or "unknown"] += 1
        if call.ended_at:
            ended = call.ended_at if call.ended_at.tzinfo else call.ended_at.replace(tzinfo=timezone.utc)
            seconds += max(0.0, (ended - started).total_seconds())
        if call_cost:
            cost += call_cost.total_inr
        if metrics:
            barge += metrics.barge_ins
            for stage in STAGES:
                data = (metrics.stages or {}).get(stage) or {}
                if data.get("count"):
                    stage_p50[stage].append(data["p50"])
                    stage_p95[stage].append(data["p95"])
    minutes = seconds / 60
    return {
        "days": days,
        "calls": sum(per_day.values()),
        "per_day": [{"day": (today - timedelta(days=i)).isoformat(),
                     "calls": per_day.get((today - timedelta(days=i)).isoformat(), 0)} for i in range(days - 1, -1, -1)],
        "outcomes": dict(outcomes),
        "minutes": round(minutes, 1),
        "cost_inr": round(cost, 2),
        "cost_per_min_inr": round(cost / minutes, 2) if minutes else 0.0,
        "cost_alert_inr_per_min": settings.COST_ALERT_INR_PER_MIN,
        "barge_ins": barge,
        "latency": {s: {"p50": round(statistics.median(stage_p50[s])) if stage_p50[s] else None,
                        "p95": round(max(stage_p95[s])) if stage_p95[s] else None,
                        "calls": len(stage_p50[s])} for s in STAGES},
    }


@router.get("")
async def metrics(days: int = 30, account: Account = Depends(current_account), db: AsyncSession = Depends(get_session)):
    days = max(1, min(days, 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (await db.execute(
        select(Call, CallMetrics, CallCost)
        .outerjoin(CallMetrics, CallMetrics.call_id == Call.id)
        .outerjoin(CallCost, CallCost.call_id == Call.id)
        .where(Call.user_id == account.user_id, Call.started_at >= since))).all()
    return summarize(rows, days)
