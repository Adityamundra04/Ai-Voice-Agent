"""
Latency and cost report from saved calls (p50/p95 first audio, cost per minute).

    python -m eval.latency_report               # last 7 days
    python -m eval.latency_report --days 30 --save

Latency is stored per call as p50/p95 for each stage (stt, llm_ttft, tts, first_audio). The report shows the
median of the per-call p50s and the worst per-call p95, plus total cost / total talk minutes.
--save writes a markdown copy to eval/reports/.
"""

import argparse
import asyncio
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from backend.config import settings
from backend.db.base import dispose_engine, get_sessionmaker
from backend.db.models import Call, CallCost, CallMetrics

STAGES = [("first_audio", "Caller stops → agent audio starts"), ("stt", "Speech-to-text"),
          ("llm_ttft", "LLM first token"), ("tts", "Text-to-speech (first sentence)")]
TARGET_FIRST_AUDIO_MS = 1500


def build_report(rows, days: int) -> str:
    """rows: (Call, CallMetrics | None, CallCost | None)."""
    lines = [f"# Latency & cost report — last {days} days", "",
             f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} · {len(rows)} calls", ""]
    if not rows:
        return "\n".join([*lines, "No calls saved in this period."])

    lines += ["| Stage | median p50 (ms) | worst p95 (ms) | calls |", "|---|---|---|---|"]
    for key, label in STAGES:
        p50s = [m.stages[key]["p50"] for _, m, _ in rows if m and m.stages.get(key, {}).get("count")]
        p95s = [m.stages[key]["p95"] for _, m, _ in rows if m and m.stages.get(key, {}).get("count")]
        if p50s:
            lines.append(f"| {label} | {statistics.median(p50s):.0f} | {max(p95s):.0f} | {len(p50s)} |")
        else:
            lines.append(f"| {label} | – | – | 0 |")

    minutes = sum(((c.ended_at or c.started_at) - c.started_at).total_seconds() for c, _, _ in rows) / 60
    cost = sum(k.total_inr for _, _, k in rows if k)
    barge = sum(m.barge_ins for _, m, _ in rows if m)
    outcomes: dict[str, int] = {}
    for c, _, _ in rows:
        outcomes[c.outcome or "unknown"] = outcomes.get(c.outcome or "unknown", 0) + 1

    per_min = cost / minutes if minutes else 0.0
    lines += ["", f"- Talk time: {minutes:.1f} min · total cost ₹{cost:.2f} · **₹{per_min:.2f} per minute**"
              f" (alert above ₹{settings.COST_ALERT_INR_PER_MIN:.2f})",
              f"- Interruptions (barge-ins): {barge}",
              "- Outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(outcomes.items()))]
    fa = [m.stages["first_audio"]["p50"] for _, m, _ in rows if m and m.stages.get("first_audio", {}).get("count")]
    if fa:
        ok = statistics.median(fa) <= TARGET_FIRST_AUDIO_MS
        lines.append(f"- First-audio target {TARGET_FIRST_AUDIO_MS} ms: {'met ✅' if ok else 'missed ❌'}")
    return "\n".join(lines)


async def load_rows(days: int):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    async with get_sessionmaker()() as db:
        q = (select(Call, CallMetrics, CallCost)
             .outerjoin(CallMetrics, CallMetrics.call_id == Call.id)
             .outerjoin(CallCost, CallCost.call_id == Call.id)
             .where(Call.started_at >= since).order_by(Call.started_at))
        return (await db.execute(q)).all()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    try:
        report = build_report(await load_rows(args.days), args.days)
    finally:
        await dispose_engine()
    print(report)
    if args.save:
        out = Path(__file__).parent / "reports" / f"latency-{datetime.now():%Y%m%d-%H%M}.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text(report, encoding="utf-8")
        print(f"\nSaved {out}")


if __name__ == "__main__":
    asyncio.run(main())
