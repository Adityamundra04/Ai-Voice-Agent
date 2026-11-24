"""
BM25 keyword search implementation for the knowledge base.
Extracted to separate module to avoid circular imports.
"""
import math
import re
import time
from collections import Counter
from typing import List

from sqlalchemy import select

from backend.config import settings
from backend.db.models import KBChunk
from backend.db.recorder import recorder

STOPWORDS = set(
    "a an the is are was were be to of and or in on at for with what when where how which who do does did can "
    "i you we they it this that my your our please tell me about hai hain ka ki ke ko se mein me kya kaise kab "
    "kahan aap hum main है हैं का की के को से में क्या कैसे कब कहाँ आप हम मैं और या भी".split()
)


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 0
        df = Counter(w for c in self.tf for w in c)
        n = len(docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def search(self, query: str, k: int = 4) -> list[tuple[float, str]]:
        q = tokens(query)
        scored = []
        for i, tf in enumerate(self.tf):
            score = 0.0
            for w in q:
                f = tf.get(w)
                if f:
                    score += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / (self.avg or 1)))
            if score > 0:
                scored.append((score, self.docs[i]))
        # Only return results with positive scores
        scored = [(s, d) for s, d in scored if s > 0]
        return sorted(scored, reverse=True)[:k]


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+|[ऀ-ॿ]+", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 1]


# ---------------- per-account index (cached) ----------------
_index: dict[str, tuple[float, BM25]] = {}


def invalidate(user_id: str) -> None:
    _index.pop(user_id, None)


async def _load(user_id: str) -> BM25:
    hit = _index.get(user_id)
    if hit and time.monotonic() - hit[0] < 600:
        return hit[1]
    async with recorder.sessionmaker() as db:
        texts = (await db.execute(select(KBChunk.text).where(KBChunk.user_id == user_id)
                                  .order_by(KBChunk.document_id, KBChunk.idx))).scalars().all()
    index = BM25(list(texts))
    _index[user_id] = (time.monotonic(), index)
    return index


async def search(user_id: str | None, query: str, k: int | None = None) -> list[str]:
    """Legacy BM25-only search (for backward compatibility)."""
    if not user_id or not (recorder.enabled and recorder.sessionmaker) or not query.strip():
        return []
    index = await _load(user_id)
    return [text for _, text in index.search(query, k or settings.KB_TOP_K)]