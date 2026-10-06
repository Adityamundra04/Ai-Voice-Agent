"""Measure pipeline stages and summarise p50/p95 latency."""

import statistics
import time
from collections.abc import Iterable
from contextlib import contextmanager


class StageTimer:
    """Collects millisecond timings per stage, e.g. stt, llm_ttft, tts_ttfa, total."""

    def __init__(self) -> None:
        self.timings: dict[str, list[float]] = {}

    @contextmanager
    def measure(self, stage: str):
        start = time.perf_counter()
        try:
            yield
        finally:
            self.record(stage, (time.perf_counter() - start) * 1000)

    def record(self, stage: str, ms: float) -> None:
        self.timings.setdefault(stage, []).append(round(ms, 1))

    def summary(self) -> dict[str, dict[str, float]]:
        return {stage: percentiles(values) for stage, values in self.timings.items()}


def percentiles(values: Iterable[float]) -> dict[str, float]:
    data = sorted(values)
    if not data:
        return {"count": 0, "p50": 0.0, "p95": 0.0}
    if len(data) == 1:
        return {"count": 1, "p50": data[0], "p95": data[0]}
    cuts = statistics.quantiles(data, n=100, method="inclusive")
    return {"count": len(data), "p50": round(cuts[49], 1), "p95": round(cuts[94], 1)}
