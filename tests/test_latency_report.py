from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from eval.latency_report import build_report


def test_report_numbers():
    t0 = datetime(2026, 10, 1, 10, tzinfo=timezone.utc)
    rows = [
        (NS(started_at=t0, ended_at=t0 + timedelta(minutes=2), outcome="relayed"),
         NS(stages={"first_audio": {"count": 3, "p50": 900, "p95": 1400}}, barge_ins=1), NS(total_inr=1.0)),
        (NS(started_at=t0, ended_at=t0 + timedelta(minutes=2), outcome="message"),
         NS(stages={"first_audio": {"count": 2, "p50": 1100, "p95": 2000}}, barge_ins=0), NS(total_inr=0.6)),
    ]
    report = build_report(rows, 7)
    assert "| 1000 | 2000 | 2 |" in report
    assert "₹0.40 per minute" in report and "met ✅" in report
    assert "message 1, relayed 1" in report


def test_report_empty():
    assert "No calls" in build_report([], 7)
