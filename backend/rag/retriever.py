"""
RAG Retriever module.
Loads FAISS index and retrieves relevant chunks for a query.
"""

import json
import logging
import os
from pathlib import Path
from typing import List, Dict, Any
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from backend.config import settings

# Configure logging
logger = logging.getLogger("rag.retriever")

# ============================================================
# Configuration
# ============================================================

VECTORSTORE_DIR = Path(__file__).resolve().parent / "vectorstore"
INDEX_PATH = VECTORSTORE_DIR / "index.faiss"
METADATA_PATH = VECTORSTORE_DIR / "metadata.json"

EMBEDDING_MODEL_NAME = os.getenv(
    "RAG_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2"
)

DEFAULT_TOP_K = int(os.getenv("RAG_TOP_K", "4"))

# ============================================================
# Global cache for index and model (loaded once)
# ============================================================

_index: faiss.IndexFlatIP | None = None
_chunks: List[Dict[str, Any]] | None = None
_model: SentenceTransformer | None = None


def _load_resources():
    """Load FAISS index, metadata, and embedding model (lazy initialization)."""
    global _index, _chunks, _model

    if _index is None:
        if not INDEX_PATH.exists() or not METADATA_PATH.exists():
            raise FileNotFoundError(
                "RAG vector store is not initialized. Run:\n"
                "python -m backend.rag.ingest"
            )

        logger.info(f"Loading FAISS index from {INDEX_PATH}")
        _index = faiss.read_index(str(INDEX_PATH))

        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        _chunks = metadata["chunks"]
        logger.info(f"Loaded {len(_chunks)} chunks from metadata")

    if _model is None:
        logger.info(f"Loading embedding model: {EMBEDDING_MODEL_NAME}")
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)


# ============================================================
# Retrieval Function
# ============================================================

def retrieve_context(query: str, top_k: int = DEFAULT_TOP_K) -> List[Dict[str, Any]]:
    """
    Retrieve top-k relevant chunks for the given query.

    Args:
        query: User's question/text
        top_k: Number of chunks to retrieve (default: 4)

    Returns:
        List of dicts with text, source, page, and score
    """
    _load_resources()

    # Generate query embedding
    query_embedding = _model.encode([query], normalize_embeddings=True)
    query_embedding = query_embedding.astype(np.float32)

    # Search FAISS (Inner Product = cosine similarity for normalized vectors)
    scores, indices = _index.search(query_embedding, top_k)

    # Build results
    results = []
    for rank, (score, idx) in enumerate(zip(scores[0], indices[0])):
        if idx < 0 or idx >= len(_chunks):
            continue

        chunk = _chunks[idx]
        results.append({
            "text": chunk["text"],
            "source": chunk["source"],
            "page": chunk["page"],
            "score": float(score),
            "chunk_id": chunk["chunk_id"],
        })

    logger.info(f"[RAG] Query: '{query[:80]}...' retrieved {len(results)} chunks")
    for i, r in enumerate(results):
        logger.debug(f"  {i+1}. Page {r['page']} | Score: {r['score']:.4f} | {r['text'][:80]}...")

    return results


# ============================================================
# CLI for testing
# ============================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m backend.rag.retriever \"your query here\"")
        sys.exit(1)

    query = " ".join(sys.argv[1:])
    print(f"\nQuery: {query}\n")
    print("Top results:\n")

    results = retrieve_context(query)

    if not results:
        print("No results found.")
    else:
        for i, r in enumerate(results, 1):
            print(f"{i}. Page {r['page']}")
            print(f"   Score: {r['score']:.4f}")
            print(f"   Text: {r['text'][:300]}...")
            print()