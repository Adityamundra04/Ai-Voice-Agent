"""
FAQ knowledge base: the business uploads documents (PDF, TXT, MD, CSV) or types FAQs;
the agent answers callers from them.

Retrieval is BM25 keyword search over chunks stored in the database: no model downloads, works for
Hindi (Devanagari) and English, and is fast enough for hundreds of pages per business.
"""

import io
import math
import re
import time
from collections import Counter

from sqlalchemy import select

from backend.config import settings
from backend.db.models import KBChunk, KBDocument
from backend.db.recorder import recorder

SUPPORTED = (".pdf", ".txt", ".md", ".csv")
STOPWORDS = set(
    "a an the is are was were be to of and or in on at for with what when where how which who do does did can "
    "i you we they it this that my your our please tell me about hai hain ka ki ke ko se mein me kya kaise kab "
    "kahan aap hum main है हैं का की के को से में क्या कैसे कब कहाँ आप हम मैं और या भी".split()
)


class KBError(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if not name.endswith(SUPPORTED):
        raise KBError(f"Unsupported file type; use {', '.join(SUPPORTED)}")
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader
        except ImportError:
            raise KBError("PDF support needs pypdf (pip install -r requirements.txt)")
        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as exc:
            raise KBError(f"Could not read the PDF: {exc}")
    else:
        text = data.decode("utf-8", errors="replace")
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) < 20:
        raise KBError("No text found (scanned PDFs need OCR first)")
    return text


def chunk(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    """Split on paragraphs, then sentences, into ~size-character chunks with a little overlap."""
    size = size or settings.KB_CHUNK_SIZE
    overlap = overlap if overlap is not None else settings.KB_CHUNK_OVERLAP
    pieces: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        if not para:
            continue
        if len(para) <= size:
            pieces.append(para)
            continue
        for sentence in re.split(r"(?<=[.!?।])\s+", para):
            pieces.append(sentence)
    chunks, current = [], ""
    for piece in pieces:
        while len(piece) > size:  # one huge sentence
            chunks.append(piece[:size])
            piece = piece[size - overlap:]
        if len(current) + len(piece) + 1 > size and current:
            chunks.append(current)
            current = current[-overlap:] + " " + piece if overlap else piece
        else:
            current = f"{current} {piece}".strip()
    if current:
        chunks.append(current)
    return chunks


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+|[ऀ-ॿ]+", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 1]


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
        return sorted(scored, reverse=True)[:k]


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
    if not user_id or not (recorder.enabled and recorder.sessionmaker) or not query.strip():
        return []
    index = await _load(user_id)
    return [text for _, text in index.search(query, k or settings.KB_TOP_K)]


async def add_document(user_id: str, filename: str, text: str) -> dict:
    parts = chunk(text)
    async with recorder.sessionmaker() as db:
        doc = KBDocument(user_id=user_id, filename=filename[:255], chars=len(text), chunks=len(parts))
        db.add(doc)
        await db.flush()
        for i, part in enumerate(parts):
            db.add(KBChunk(document_id=doc.id, user_id=user_id, idx=i, text=part))
        await db.commit()
        result = {"id": doc.id, "filename": doc.filename, "chars": doc.chars, "chunks": doc.chunks}
    invalidate(user_id)
    return result


async def list_documents(user_id: str) -> list[dict]:
    async with recorder.sessionmaker() as db:
        rows = (await db.execute(select(KBDocument).where(KBDocument.user_id == user_id)
                                 .order_by(KBDocument.created_at.desc()))).scalars()
        return [{"id": d.id, "filename": d.filename, "chars": d.chars, "chunks": d.chunks,
                 "created_at": d.created_at.isoformat() if d.created_at else None} for d in rows]


async def delete_document(user_id: str, doc_id: str) -> bool:
    from sqlalchemy import delete

    async with recorder.sessionmaker() as db:
        doc = (await db.execute(select(KBDocument).where(KBDocument.id == doc_id, KBDocument.user_id == user_id))).scalar_one_or_none()
        if doc is None:
            return False
        await db.execute(delete(KBChunk).where(KBChunk.document_id == doc_id, KBChunk.user_id == user_id))
        await db.delete(doc)
        await db.commit()
    invalidate(user_id)
    return True
