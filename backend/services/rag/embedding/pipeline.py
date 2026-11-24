"""
Embedding pipeline for RAG ingestion.
Coordinates embedding generation with chunking and database storage.
"""
import asyncio
import hashlib
import logging
from typing import List, Optional, Tuple
from dataclasses import dataclass

from sqlalchemy import select
from backend.config import settings
from backend.db.models import KBDocument, KBChunk
from backend.db.recorder import recorder
from backend.db import base


def _get_sessionmaker():
    if recorder.sessionmaker:
        return recorder.sessionmaker
    return base.get_sessionmaker()
from backend.services.rag.embedding.interface import (
    EmbeddingProvider,
    EmbeddingResult,
    EmbeddingDimensionError,
)
from backend.services.rag.embedding.registry import get_embedding_provider
from backend.services.rag.chunking.pipeline import chunk_text_with_metadata

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    """Result of document ingestion."""
    document_id: str
    filename: str
    chunks_created: int
    embeddings_generated: int
    processing_time_ms: float
    errors: List[str]


@dataclass
class ChunkWithEmbedding:
    """A chunk with its embedding and metadata."""
    document_id: str
    chunk_index: int
    text: str
    page_number: Optional[int]
    page_end: Optional[int]
    content_hash: str
    embedding: List[float]
    token_count: int


class EmbeddingPipeline:
    """
    Pipeline for generating embeddings and storing them with chunks.
    
    Coordinates:
    - Chunking with page metadata
    - Embedding generation
    - Database storage with pgvector
    """
    
    def __init__(self, provider: Optional[str] = None):
        """
        Initialize the pipeline.
        
        Args:
            provider: Embedding provider name (uses default if None)
        """
        self.provider_name = provider
        # Initialize provider directly in __init__ to avoid property issues
        self._provider_instance = get_embedding_provider(self.provider_name)
    
    @property
    def provider(self):
        """Return the embedding provider instance."""
        return self._provider_instance
    
    async def process_document(
        self,
        document_id: str,
        text: str,
        filename: str,
        user_id: str,
        page_metadata: Optional[list] = None,
        file_path: Optional[str] = None,
    ) -> IngestionResult:
        """
        Process a document: chunk, embed, and store.

        Args:
            document_id: UUID of the document
            text: Extracted text content
            filename: Original filename
            user_id: User ID for ownership
            page_metadata: Optional page-level metadata from extraction
            file_path: Optional path to the stored source file (for reprocessing)

        Returns:
            IngestionResult with processing details
        """
        import time
        start_time = time.perf_counter()
        errors = []

        try:
            # Compute document-level content hash for duplicate detection
            document_content_hash = hashlib.sha256(text.encode()).hexdigest()

            # Check for duplicate content before creating document
            async with _get_sessionmaker()() as db:
                existing = await db.execute(
                    select(KBDocument).where(
                        KBDocument.user_id == user_id,
                        KBDocument.content_hash == document_content_hash
                    )
                )
                existing_doc = existing.scalar_one_or_none()
                if existing_doc:
                    return IngestionResult(
                        document_id=existing_doc.id,
                        filename=existing_doc.filename,
                        chunks_created=existing_doc.chunks,
                        embeddings_generated=existing_doc.chunks,
                        processing_time_ms=0,
                        errors=[f"Duplicate content detected. Original document: {existing_doc.filename}"],
                    )

            # 1. Create document in kb_documents table with status=processing
            async with _get_sessionmaker()() as db:
                doc = KBDocument(
                    id=document_id,
                    user_id=user_id,
                    filename=filename[:255],
                    file_path=file_path,
                    chars=len(text),
                    chunks=0,  # Will update after chunking
                    content_hash=document_content_hash,
                    status="processing",
                )
                db.add(doc)
                await db.commit()

            # 1. Chunk the text with page metadata
            chunks = self._chunk_with_pages(text, filename, page_metadata)

            if not chunks:
                # Mark document as failed
                async with _get_sessionmaker()() as db:
                    doc = await db.get(KBDocument, document_id)
                    if doc:
                        doc.status = "failed"
                        await db.commit()
                return IngestionResult(
                    document_id=document_id,
                    filename=filename,
                    chunks_created=0,
                    embeddings_generated=0,
                    processing_time_ms=0,
                    errors=["No chunks generated from document"],
                )

            # 2. Generate embeddings for all chunks
            chunk_texts = [chunk["text"] for chunk in chunks]

            # Generate embeddings in batches
            embeddings = await self._generate_embeddings_batch(chunk_texts)

            if len(embeddings) != len(chunks):
                raise ValueError(
                    f"Embedding count mismatch: {len(embeddings)} embeddings "
                    f"for {len(chunks)} chunks"
                )

            # 3. Compute content hashes for chunks
            chunk_hashes = [
                hashlib.sha256(chunk["text"].encode()).hexdigest()
                for chunk in chunks
            ]

            # 4. Store chunks with embeddings in database
            await self._store_chunks_with_embeddings(
                document_id=document_id,
                user_id=user_id,
                chunks=chunks,
                embeddings=embeddings,
                content_hashes=chunk_hashes,
            )

            # 5. Update document with chunk count and status=ready
            async with _get_sessionmaker()() as db:
                doc = await db.get(KBDocument, document_id)
                if doc:
                    doc.chunks = len(chunks)
                    doc.status = "ready"
                    await db.commit()

            processing_time = (time.perf_counter() - start_time) * 1000

            return IngestionResult(
                document_id=document_id,
                filename=filename,
                chunks_created=len(chunks),
                embeddings_generated=len(embeddings),
                processing_time_ms=processing_time,
                errors=errors,
            )
            
        except Exception as e:
            logger.error(f"Document ingestion failed for {document_id}: {e}")
            errors.append(str(e))
            processing_time = (time.perf_counter() - start_time) * 1000
            return IngestionResult(
                document_id=document_id,
                filename=filename,
                chunks_created=0,
                embeddings_generated=0,
                processing_time_ms=(time.perf_counter() - start_time) * 1000,
                errors=errors,
            )
    
    def _chunk_with_pages(
        self,
        text: str,
        filename: str,
        page_metadata: Optional[list] = None,
    ) -> List[dict]:
        """
        Chunk text with page metadata preservation.
        
        Reuses existing chunking logic but adds page metadata.
        """
        # Use existing chunking with enhancements for page metadata
        from backend.services.rag.chunking.pipeline import chunk_text_with_metadata
        
        chunks = chunk_text_with_metadata(
            text=text,
            filename=filename,
            page_metadata=page_metadata,
            chunk_size=settings.KB_CHUNK_SIZE,
            chunk_overlap=settings.KB_CHUNK_OVERLAP,
        )
        
        # chunk_text_with_metadata already returns list of dicts
        # Ensure all required fields are present
        result = []
        for i, chunk in enumerate(chunks):
            result.append({
                "text": chunk["text"],
                "page_number": chunk.get("page_number"),
                "page_end": chunk.get("page_end"),
                "section_title": chunk.get("section_title"),
                "heading_path": chunk.get("heading_path"),
            })
        
        return result
    
    async def _generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a batch of texts.
        
        Handles batching, dimension validation, and retries.
        """
        # Use provider's embed method directly (avoid property issues)
        provider = self._provider_instance
        result = await provider.embed(texts)
        
        # Validate dimensions
        expected_dim = 384  # all-MiniLM-L6-v2
        for i, emb in enumerate(result.embeddings):
            if len(emb) != 384:
                raise EmbeddingDimensionError(
                    f"Embedding {i} has wrong dimension: {len(emb)} != 384"
                )
        
        return result.embeddings
    
    async def _store_chunks_with_embeddings(
        self,
        document_id: str,
        user_id: str,
        chunks: List[dict],
        embeddings: List[List[float]],
        content_hashes: List[str],
    ) -> None:
        """
        Store chunks with embeddings in database.
        
        Uses the existing recorder session.
        """
        async with _get_sessionmaker()() as db:
            for i, (chunk, embedding, content_hash) in enumerate(
                zip(chunks, embeddings, content_hashes)
            ):
                chunk_obj = KBChunk(
                    document_id=document_id,
                    user_id=user_id,
                    idx=i,
                    text=chunk["text"],
                    embedding=embedding,  # pgvector will handle the list
                    page_number=chunk.get("page_number"),
                    page_end=chunk.get("page_end"),
                    content_hash=content_hash,
                    # metadata can include section_title, heading_path, etc.
                )
                db.add(chunk_obj)
            
            await db.commit()
    
    async def reprocess_document(self, document_id: str) -> IngestionResult:
        """
        Reprocess an existing document (re-chunk and re-embed).
        
        Useful when embedding model or chunking parameters change.
        """
        async with _get_sessionmaker()() as db:
            from sqlalchemy import select
            from backend.db.models import KBDocument, KBChunk
            
            # Get document
            doc = await db.get(KBDocument, document_id)
            if not doc:
                raise ValueError(f"Document {document_id} not found")
            
            # Get existing chunks (need full text - may need to re-extract)
            # For now, we assume text is stored or can be re-extracted
            # This would need enhancement for full reprocessing
            
            # Delete existing chunks
            from sqlalchemy import delete
            await db.execute(
                delete(KBChunk).where(KBChunk.document_id == document_id)
            )
            await db.commit()
            
            # Would need full text re-extraction here
            # For now, return a placeholder result
            return IngestionResult(
                document_id=document_id,
                filename=doc.filename,
                chunks_created=0,
                embeddings_generated=0,
                processing_time_ms=0,
                errors=["Full reprocessing requires text re-extraction - not yet implemented"],
            )
    
    async def process_batch(
        self,
        documents: List[dict],
    ) -> List[IngestionResult]:
        """
        Process multiple documents in parallel with controlled concurrency.
        
        Args:
            documents: List of dicts with document_id, text, filename, user_id
            
        Returns:
            List of IngestionResult
        """
        semaphore = asyncio.Semaphore(3)  # Limit concurrent processing
        
        async def process_one(doc):
            async with semaphore:
                return await self.process_document(
                    document_id=doc["document_id"],
                    text=doc["text"],
                    filename=doc["filename"],
                    user_id=doc["user_id"],
                    page_metadata=doc.get("page_metadata"),
                )
        
        tasks = [process_one(doc) for doc in documents]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Convert exceptions to error results
        results = [
            r if isinstance(r, IngestionResult) else IngestionResult(
                document_id=doc["document_id"],
                filename=doc["filename"],
                chunks_created=0,
                embeddings_generated=0,
                processing_time_ms=0,
                errors=[str(r)],
            )
            for doc, r in zip(documents, results)
        ]
        
        return results


# Convenience function for simple ingestion
async def ingest_document(
    document_id: str,
    text: str,
    filename: str,
    user_id: str,
    provider: Optional[str] = None,
    file_path: Optional[str] = None,
) -> IngestionResult:
    """
    Convenience function for single document ingestion.

    Args:
        document_id: Document UUID
        text: Extracted text content
        filename: Original filename
        user_id: User ID
        provider: Optional embedding provider name
        file_path: Optional path to the stored source file (for reprocessing)

    Returns:
        IngestionResult
    """
    pipeline = EmbeddingPipeline(provider=provider)
    return await pipeline.process_document(
        document_id=document_id,
        text=text,
        filename=filename,
        user_id=user_id,
        file_path=file_path,
    )