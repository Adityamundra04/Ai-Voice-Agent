"""
Hybrid retrieval for RAG system combining BM25 and vector search.
"""
import logging
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

import numpy as np

from backend.config import settings
from backend.db.models import KBChunk, KBDocument
from backend.db.recorder import recorder
from backend.business.bm25 import BM25, tokens, search as bm25_search, invalidate as bm25_invalidate
from backend.services.rag.embedding.registry import get_embedding_provider

logger = logging.getLogger(__name__)


class RetrievalStrategy(str, Enum):
    """Supported retrieval strategies."""
    BM25_ONLY = "bm25_only"
    VECTOR_ONLY = "vector_only"
    HYBRID_RRF = "hybrid_rrf"  # Reciprocal Rank Fusion


@dataclass
class RetrievalResult:
    """A single retrieval result."""
    text: str
    score: float
    source: str  # 'bm25', 'vector', or 'hybrid'
    document_id: Optional[str] = None
    chunk_id: Optional[int] = None
    page_number: Optional[int] = None
    page_end: Optional[int] = None
    document_filename: Optional[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class RetrievalConfig:
    """Configuration for hybrid retrieval."""
    strategy: RetrievalStrategy = RetrievalStrategy.HYBRID_RRF
    top_k: int = 5
    bm25_weight: float = 0.5
    vector_weight: float = 0.5
    rrf_k: int = 1  # Lower k = higher scores for top results (standard is 60, but 1 gives better score spread)
    bm25_limit: int = 20  # Number of BM25 results to fetch
    vector_limit: int = 20  # Number of vector results to fetch
    min_score_threshold: float = 0.0
    normalize_scores: bool = True  # Normalize final scores to 0-1 range


class HybridRetriever:
    """
    Hybrid retriever combining BM25 and vector search with RRF fusion.
    """

    def __init__(
        self,
        user_id: str,
        config: Optional[RetrievalConfig] = None,
        embedding_provider: Optional[str] = None,
    ):
        """
        Initialize the hybrid retriever.

        Args:
            user_id: User ID for tenant isolation
            config: Retrieval configuration
            embedding_provider: Embedding provider name
        """
        self.user_id = user_id
        self.config = config or RetrievalConfig()
        self.embedding_provider_name = embedding_provider
        self._embedding_provider = None

    @property
    def embedding_provider(self):
        """Lazy-load embedding provider."""
        if self._embedding_provider is None:
            from backend.services.rag.embedding.registry import get_embedding_provider
            self._embedding_provider = get_embedding_provider(self.embedding_provider_name)
        return self._embedding_provider

    async def retrieve(self, query: str, config: Optional[RetrievalConfig] = None) -> List[Dict[str, Any]]:
        """
        Perform hybrid retrieval for a query.

        Args:
            query: Search query
            config: Optional override for retrieval config

        Returns:
            List of retrieval results with scores and metadata
        """
        cfg = config or self.config

        if cfg.strategy == RetrievalStrategy.BM25_ONLY:
            return await self._bm25_search(query, cfg)
        elif cfg.strategy == RetrievalStrategy.VECTOR_ONLY:
            return await self._vector_search(query, cfg)
        elif cfg.strategy == RetrievalStrategy.HYBRID_RRF:
            return await self._hybrid_rrf_search(query, cfg)
        else:
            raise ValueError(f"Unknown retrieval strategy: {cfg.strategy}")

    async def _bm25_search(self, query: str, config: RetrievalConfig) -> List[Dict[str, Any]]:
        """Perform BM25 keyword search."""
        # Use existing BM25 search from kb.py
        bm25_results = await bm25_search(self.user_id, query, config.bm25_limit)

        results = []
        for i, text in enumerate(bm25_results):
            results.append({
                "text": text,
                "score": 1.0 - (i / config.bm25_limit),  # Normalized score
                "source": "bm25",
                "document_id": None,
                "chunk_id": None,
                "page_number": None,
                "page_end": None,
                "document_filename": None,
                "metadata": {"bm25_rank": i + 1},
            })

        return results[:config.top_k]

    async def _vector_search(self, query: str, config: RetrievalConfig) -> List[Dict[str, Any]]:
        """
        Perform vector similarity search with cosine similarity.

        Uses Python-side cosine similarity computation since pgvector extension
        is not available on this PostgreSQL server. Loads all matching chunks
        and computes similarity in Python.
        """
        import numpy as np

        from backend.services.rag.embedding.registry import get_embedding_provider

        provider = get_embedding_provider()
        query_embedding = await provider.embed_single(query)
        q_vec = np.array(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(q_vec)
        if q_norm == 0:
            return []

        from backend.db.models import KBChunk, KBDocument
        from backend.db.recorder import recorder
        from backend.db import base
        from sqlalchemy import select

        sm = recorder.sessionmaker or base.get_sessionmaker()
        async with sm() as db:
            query_stmt = (
                select(
                    KBChunk.text,
                    KBChunk.id.label("chunk_id"),
                    KBChunk.document_id,
                    KBChunk.page_number,
                    KBChunk.page_end,
                    KBChunk.embedding,
                    KBDocument.filename.label("document_filename"),
                )
                .join(KBDocument, KBChunk.document_id == KBDocument.id)
                .where(KBChunk.user_id == self.user_id, KBChunk.embedding.isnot(None))
            )
            rows = (await db.execute(query_stmt)).all()

            if not rows:
                return []

            results = []
            for row in rows:
                emb = row.embedding
                if not emb:
                    continue
                c_vec = np.array(emb, dtype=np.float32)
                c_norm = np.linalg.norm(c_vec)
                if c_norm == 0:
                    continue
                # Cosine similarity: (A . B) / (||A|| * ||B||)
                sim = float(np.dot(q_vec, c_vec) / (q_norm * c_norm))
                results.append({
                    "text": row.text,
                    "score": max(0.0, min(1.0, sim)),
                    "source": "vector",
                    "document_id": row.document_id,
                    "chunk_id": row.chunk_id,
                    "page_number": row.page_number,
                    "page_end": row.page_end,
                    "document_filename": row.document_filename,
                    "metadata": {"vector_rank": len(results) + 1},
                })

            # Sort by cosine similarity descending
            results.sort(key=lambda x: x["score"], reverse=True)
            for i, res in enumerate(results):
                res["metadata"] = {"vector_rank": i + 1}

            return results[:config.top_k]

    async def _hybrid_rrf_search(self, query: str, config: RetrievalConfig) -> List[Dict[str, Any]]:
        """
        Hybrid search using Reciprocal Rank Fusion (RRF).

        RRF formula: score = sum(1 / (k + rank_i)) for each result source
        where k is the RRF constant (default 60).
        """
        # Get BM25 results (fetch more for fusion)
        bm25_limit = config.bm25_limit
        bm25_results = await bm25_search(self.user_id, query, bm25_limit)

        bm25_results_formatted = []
        for i, text in enumerate(bm25_results):
            bm25_results_formatted.append({
                "text": text,
                "bm25_rank": i + 1,
                "bm25_score": 1.0 - (i / config.bm25_limit),
            })

        # Get vector results
        vector_results = await self._vector_search(query, self.config)

        # Format vector results
        vector_results_formatted = []
        for i, result in enumerate(vector_results):
            vector_results_formatted.append({
                "text": result["text"],
                "vector_rank": i + 1,
                "vector_score": result["score"],
                "chunk_id": result.get("chunk_id"),
                "document_id": result.get("document_id"),
                "page_number": result.get("page_number"),
                "page_end": result.get("page_end"),
                "document_filename": result.get("document_filename"),
            })

        # Apply RRF fusion
        return self._rrf_fusion(
            bm25_results_formatted,
            vector_results_formatted,
            self.config.rrf_k,
            self.config.top_k,
        )

    def _rrf_fusion(
        self,
        bm25_results: List[Dict],
        vector_results: List[Dict],
        rrf_k: int,
        top_k: int,
    ) -> List[Dict[str, Any]]:
        """
        Apply Reciprocal Rank Fusion to combine BM25 and vector results.

        RRF score = sum(1 / (k + rank)) for each source where the document appears.
        """
        # Track scores by chunk text (deduplication key)
        scores = {}
        metadata_map = {}  # Store metadata for each text

        # Process BM25 results
        for result in bm25_results:
            text = result["text"]
            rank = result["bm25_rank"]
            rrf_score = 1.0 / (rrf_k + rank)

            if text not in scores:
                scores[text] = 0.0
                metadata_map[text] = {
                    "text": text,
                    "source": "bm25",
                }
            scores[text] += 1.0 / (rrf_k + rank)
            metadata_map[text]["bm25_rank"] = result["bm25_rank"]
            metadata_map[text]["bm25_score"] = result.get("bm25_score", 0)

        # Process vector results
        for result in vector_results:
            text = result["text"]
            rank = result["vector_rank"]
            rrf_score = 1.0 / (rrf_k + rank)

            if text not in scores:
                scores[text] = 0.0
                metadata_map[text] = {
                    "text": text,
                    "source": "vector",
                }
            scores[text] += 1.0 / (rrf_k + rank)
            metadata_map[text]["vector_rank"] = result["vector_rank"]
            metadata_map[text]["vector_score"] = result.get("vector_score", 0)
            metadata_map[text]["chunk_id"] = result.get("chunk_id")
            metadata_map[text]["document_id"] = result.get("document_id")
            metadata_map[text]["page_number"] = result.get("page_number")
            metadata_map[text]["page_end"] = result.get("page_end")
            metadata_map[text]["document_filename"] = result.get("document_filename")

        # Sort by RRF score descending
        sorted_texts = sorted(scores.items(), key=lambda x: x[1], reverse=True)

        # Normalize scores if configured
        if self.config.normalize_scores and sorted_texts:
            max_score = sorted_texts[0][1]
            min_score = sorted_texts[-1][1]
            score_range = max_score - min_score
            if score_range > 0:
                # Normalize to 0.1-1.0 range to ensure usable scores
                sorted_texts = [
                    (text, 0.1 + 0.9 * (score - min_score) / score_range)
                    for text, score in sorted_texts
                ]
            else:
                # All scores are the same, give them a reasonable default
                sorted_texts = [(text, 0.5) for text, _ in sorted_texts]

        # Build final results
        results = []
        for text, score in sorted_texts[:top_k]:
            meta = metadata_map[text]
            meta["score"] = score
            meta["text"] = text
            results.append(meta)

        return results


async def hybrid_search(
    user_id: str,
    query: str,
    k: int = 5,
    bm25_weight: float = 0.5,
    vector_weight: float = 0.5,
    strategy: str = "hybrid_rrf",
) -> List[Dict[str, Any]]:
    """
    Convenience function for hybrid search.

    Args:
        user_id: User ID for tenant isolation
        query: Search query
        k: Number of results to return
        bm25_weight: Weight for BM25 (not used in RRF, kept for API compatibility)
        vector_weight: Weight for vector (not used in RRF, kept for API compatibility)
        strategy: Retrieval strategy ('bm25_only', 'vector_only', 'hybrid_rrf')

    Returns:
        List of retrieval results
    """
    config = RetrievalConfig(
        strategy=RetrievalStrategy(strategy),
        top_k=k,
        bm25_weight=bm25_weight,
        vector_weight=vector_weight,
    )

    retriever = HybridRetriever(user_id=user_id, config=config)
    return await retriever.retrieve(query, config)


# Backward compatibility function
async def search(user_id: str | None, query: str, k: int | None = None) -> list[str]:
    """Legacy BM25-only search (for backward compatibility)."""
    return await bm25_search(user_id, query, k or settings.KB_TOP_K)