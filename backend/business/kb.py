"""
FAQ knowledge base: the business uploads documents (PDF, TXT, MD, CSV) or types FAQs;
the agent answers callers from them.

Retrieval uses hybrid BM25 + vector search over chunks stored in the database.
Supports Hindi (Devanagari) and English, with embeddings for semantic search.
"""

import io
import math
import os
import re
import time
import hashlib
import uuid
from collections import Counter
from typing import List, Optional, Dict, Any

from sqlalchemy import select, text

from backend.config import settings
from backend.db.models import KBChunk, KBDocument
from backend.db.recorder import recorder
from backend.db import base


def _sessionmaker():
    if recorder.sessionmaker:
        return recorder.sessionmaker
    return base.get_sessionmaker()

# New RAG pipeline imports
from backend.services.rag.chunking.pipeline import chunk_text_with_metadata
from backend.services.rag.embedding.pipeline import ingest_document, EmbeddingPipeline
from backend.services.rag.embedding.registry import get_embedding_provider
from backend.services.rag.retrieval import hybrid_search, RetrievalConfig, RetrievalStrategy
from backend.business.bm25 import BM25, tokens, search as bm25_search, invalidate as bm25_invalidate

# Re-export legacy search function for backward compatibility
search = bm25_search

SUPPORTED = (".pdf", ".docx", ".xlsx", ".txt", ".md", ".csv")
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
            page_texts = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text() or ""
                page_texts.append({
                    "page_number": i + 1,
                    "text": page_text,
                    "tables": [],
                    "images": [],
                })
            text = "\n\n".join((p["text"] or "") for p in page_texts)
        except Exception as exc:
            raise KBError(f"Could not read the PDF: {exc}")
    elif name.endswith(".docx"):
        try:
            from docx import Document
            doc = Document(io.BytesIO(data))
            paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        paras.append(row_text)
            text = "\n\n".join(paras)
        except Exception as exc:
            raise KBError(f"Could not read Word document: {exc}")
    elif name.endswith(".xlsx"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
            sheet_texts = []
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                rows = []
                for row in ws.iter_rows(values_only=True):
                    row_str = " | ".join(str(c).strip() for c in row if c is not None and str(c).strip())
                    if row_str:
                        rows.append(row_str)
                if rows:
                    sheet_texts.append(f"--- Sheet: {sheet} ---\n" + "\n".join(rows))
            text = "\n\n".join(sheet_texts)
        except Exception as exc:
            raise KBError(f"Could not read Excel spreadsheet: {exc}")
    else:
        text = data.decode("utf-8", errors="replace")
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) < 20:
        raise KBError("No text found (scanned PDFs need OCR first)")
    return text


def chunk(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    """Split on paragraphs, then sentences, into ~size-character chunks with a little overlap.
    
    This is the legacy BM25 chunking function - kept for backward compatibility.
    """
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





async def hybrid_search(
    user_id: str,
    query: str,
    k: int = 4,
    bm25_weight: float = 0.5,
    vector_weight: float = 0.5,
    strategy: str = "hybrid_rrf",
) -> list[dict]:
    """
    Hybrid search combining BM25 and vector similarity with RRF fusion.
    
    Returns list of dicts with: text, score, source, document_id, chunk_id, 
    page_number, page_end, document_filename, metadata
    """
    from backend.services.rag.retrieval import hybrid_search as _hybrid_search
    
    return await _hybrid_search(
        user_id=user_id,
        query=query,
        k=k,
        bm25_weight=bm25_weight,
        vector_weight=vector_weight,
        strategy=strategy,
    )


def invalidate(user_id: str) -> None:
    """Invalidate BM25 cache for a user."""
    from backend.business.bm25 import invalidate as bm25_invalidate
    bm25_invalidate(user_id)


async def add_document(user_id: str, filename: str, text: str) -> dict:
    """Add a text document and generate both chunks and vector embeddings."""
    import uuid
    from backend.services.rag.embedding.pipeline import ingest_document

    doc_id = str(uuid.uuid4())
    result = await ingest_document(
        document_id=doc_id,
        text=text,
        filename=filename,
        user_id=user_id,
        file_path=None,
    )
    invalidate(user_id)
    return {
        "id": doc_id,
        "filename": filename[:255],
        "chars": len(text),
        "chunks": result.chunks_created,
        "embeddings_generated": result.embeddings_generated,
        "status": "ready" if result.chunks_created > 0 else "failed",
    }


async def add_document_enhanced(
    user_id: str,
    filename: str,
    data: bytes,
    embedding_provider: Optional[str] = None,
) -> dict:
    """
    Enhanced document addition with full RAG pipeline:
    - Extract text with page metadata
    - Chunk with page awareness
    - Generate embeddings
    - Store in database with embeddings
    """
    from backend.services.rag.embedding.pipeline import ingest_document
    import os

    text = extract_text(filename, data)

    import uuid
    doc_id = str(uuid.uuid4())

    # Save uploaded file to disk for potential reprocessing
    upload_dir = os.path.join(os.getcwd(), "kb_uploads")
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, f"{doc_id}_{filename or 'upload.bin'}")
    with open(file_path, "wb") as f:
        f.write(data)

    result = await ingest_document(
        document_id=doc_id,
        text=text,
        filename=filename,
        user_id=user_id,
        file_path=file_path,
    )

    invalidate(user_id)

    return {
        "id": doc_id,
        "filename": filename[:255],
        "chars": len(text),
        "chunks": result.chunks_created,
        "embeddings_generated": result.embeddings_generated,
        "status": "ready" if result.chunks_created > 0 else "failed",
    }


async def list_documents(user_id: str) -> list[dict]:
    async with _sessionmaker()() as db:
        rows = (await db.execute(select(KBDocument).where(KBDocument.user_id == user_id)
                                 .order_by(KBDocument.created_at.desc()))).scalars().all()
        return [{
            "id": d.id,
            "filename": d.filename,
            "chars": d.chars,
            "chunks": d.chunks,
            "status": d.status,
            "file_path": d.file_path,
            "created_at": d.created_at.isoformat() if d.created_at else None
        } for d in rows]


async def get_document_chunks(user_id: str, doc_id: str) -> list[dict]:
    async with _sessionmaker()() as db:
        # Check if doc exists AND belongs to the user
        doc = (await db.execute(select(KBDocument).where(KBDocument.id == doc_id, KBDocument.user_id == user_id))).scalar_one_or_none()
        if not doc:
            return []
        chunks = (await db.execute(
            select(KBChunk).where(KBChunk.document_id == doc_id, KBChunk.user_id == user_id).order_by(KBChunk.idx)
        )).scalars().all()
        return [{
            "id": c.id,
            "idx": c.idx,
            "text": c.text,
            "page_number": c.page_number,
            "has_embedding": c.embedding is not None,
        } for c in chunks]


async def reprocess_document(user_id: str, doc_id: str) -> dict:
    from backend.services.rag.embedding.pipeline import ingest_document
    from backend.services.rag.embedding.registry import get_embedding_provider
    from sqlalchemy import delete

    async with _sessionmaker()() as db:
        doc = (await db.execute(select(KBDocument).where(KBDocument.id == doc_id, KBDocument.user_id == user_id))).scalar_one_or_none()
        if not doc:
            raise KBError("Document not found")

        if not doc.file_path or not os.path.exists(doc.file_path):
            raise KBError("Original document file not available for reprocessing")

        # Re-extract text from the stored file
        with open(doc.file_path, "rb") as f:
            file_data = f.read()

        try:
            text = extract_text(doc.filename, file_data)
        except KBError as exc:
            raise KBError(f"Text extraction failed during reprocessing: {exc}")

        # Delete existing chunks
        await db.execute(
            delete(KBChunk).where(KBChunk.document_id == doc_id)
        )
        await db.commit()

        # Re-ingest: chunk, embed, store
        result = await ingest_document(
            document_id=doc_id,
            text=text,
            filename=doc.filename,
            user_id=user_id,
            file_path=doc.file_path,
        )

        invalidate(user_id)

        return {
            "id": doc_id,
            "reprocessed": result.chunks_created,
            "embeddings_generated": result.embeddings_generated,
            "status": "ready" if result.chunks_created > 0 else "failed",
        }


async def delete_document(user_id: str, doc_id: str) -> bool:
    from sqlalchemy import delete

    async with _sessionmaker()() as db:
        doc = (await db.execute(select(KBDocument).where(KBDocument.id == doc_id, KBDocument.user_id == user_id))).scalar_one_or_none()
        if doc is None:
            return False
        await db.execute(delete(KBChunk).where(KBChunk.document_id == doc_id, KBChunk.user_id == user_id))
        await db.delete(doc)
        await db.commit()
    invalidate(user_id)
    return True


# Re-export for backward compatibility
__all__ = [
    "KBError",
    "extract_text",
    "chunk",
    "tokens",
    "BM25",
    "search",
    "hybrid_search",
    "add_document",
    "add_document_enhanced",
    "list_documents",
    "get_document_chunks",
    "reprocess_document",
    "delete_document",
    "invalidate",
]
