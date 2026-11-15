"""Rate limits: calls per caller number, login codes per email. In memory, per server."""

import time
from collections import defaultdict, deque

_hits: dict[str, deque] = defaultdict(deque)


def allow(key: str, limit: int, window_s: float) -> bool:
    """True if this event is allowed; records it. limit <= 0 means unlimited."""
    if limit <= 0:
        return True
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window_s:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def reset() -> None:
    _hits.clear()
