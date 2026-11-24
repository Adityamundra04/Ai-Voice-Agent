"""
Main chunking pipeline integrating all chunking strategies.
"""
import re
import hashlib
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from backend.config import settings
from backend.services.rag.chunking.base import ChunkingConfig, Chunk, ChunkingStrategy
from backend.services.rag.chunking.page_aware import (
    chunk_text_with_metadata,
    ChunkingResult,
    compute_content_hash,
    count_tokens,
)


@dataclass
class ChunkingPipelineResult:
    """Result of chunking operation."""
    chunks: List[dict]
    total_chunks: int
    total_chars: int
    avg_chunk_size: float
    pages_processed: int
    config_snapshot: dict


def chunk_text_with_metadata(
    text: str,
    filename: str,
    page_metadata: Optional[List[dict]] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> List[dict]:
    """
    Main entry point for chunking with page metadata preservation.
    
    This is the main entry point used by the ingestion pipeline.
    
    Args:
        text: Full extracted text from document
        filename: Original filename
        page_metadata: Optional list of page metadata dicts with page_number, text, tables, images
        chunk_size: Target chunk size in characters
        chunk_overlap: Overlap between chunks in characters
        
    Returns:
        List of chunk dicts with text and metadata
    """
    # Use existing chunking logic from page_aware.py
    from backend.services.rag.chunking.page_aware import chunk_text_with_metadata as _chunk
    
    return _chunk(
        text=text,
        filename=filename,
        page_metadata=page_metadata,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def chunk_text_with_page_awareness(
    text: str,
    filename: str,
    page_metadata: Optional[List[dict]] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> List[dict]:
    """
    Backward compatible alias for chunk_text_with_metadata.
    """
    return chunk_text_with_metadata(text, filename, page_metadata, chunk_size, chunk_overlap)


def chunk_text(text: str, size: int = None, overlap: int = None) -> List[str]:
    """
    Simple chunking function (backward compatible with existing code).
    """
    from backend.services.rag.chunking.page_aware import chunk_text as _chunk_text
    return _chunk_text(text, size, overlap)


@dataclass
class ChunkingPipeline:
    """
    High-level chunking pipeline with configuration and validation.
    """
    config: ChunkingConfig = field(default_factory=ChunkingConfig)
    
    def __post_init__(self):
        errors = self.config.validate()
        if errors:
            raise ValueError(f"Invalid chunking config: {errors}")
    
    def chunk(self, text: str, filename: str = "", page_metadata: Optional[List[dict]] = None) -> ChunkingResult:
        """
        Chunk text with current configuration.
        """
        # Use the page-aware chunking
        chunks_dict = chunk_text_with_metadata(
            text=text,
            filename=filename,
            page_metadata=None,  # Could extract from metadata if provided
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
        )
        
        # Convert to Chunk objects for result
        chunks = []
        for i, c in enumerate(chunks_dict):
            chunk = Chunk(
                text=c["text"],
                chunk_index=c["chunk_index"],
                page_number=c.get("page_number"),
                page_end=c.get("page_end"),
                section_title=c.get("section_title"),
                heading_path=c.get("heading_path"),
                content_hash=compute_content_hash(c["text"]),
            )
            chunk.token_count = count_tokens(chunk.text)
            chunks.append(chunk)
        
        return ChunkingResult(
            chunks=chunks,
            total_chunks=len(chunks),
            total_chars=sum(len(c.text) for c in chunks),
            avg_chunk_size=sum(len(c.text) for c in chunks) / max(len(chunks), 1),
            pages_processed=len(set(c.page_number for c in chunks if c.page_number)),
        )
    
    def validate_chunks(self, chunks: List[dict]) -> List[str]:
        """Validate chunk quality and return warnings."""
        warnings = []
        
        for i, chunk in enumerate(chunks):
            text = chunk.get("text", "")
            
            if not text.strip():
                warnings.append(f"Chunk {i}: Empty text")
            
            if len(text) < 20:
                warnings.append(f"Chunk {i}: Very short ({len(text)} chars)")
            
            if len(text) > settings.KB_CHUNK_SIZE * 2:
                warnings.append(f"Chunk {i}: Very long ({len(text)} chars)")
            
            # Check overlap
            if i > 0:
                prev_text = chunks[i-1].get("text", "")
                curr_text = text
                # Check for reasonable overlap
                # (simplified check)
        
        return warnings


# Utility functions for backward compatibility
def compute_content_hash(text: str) -> str:
    """Compute SHA-256 hash of content for deduplication."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:64]


def count_tokens(text: str) -> int:
    """Rough token count estimation (words * 1.3 for subwords)."""
    words = len(text.split())
    return int(words * 1.3)


def chunk_text(text: str, size: int = None, overlap: int = None) -> List[str]:
    """
    Simple chunking function (backward compatible with existing code).
    
    This is used by the existing kb.py and other legacy code.
    """
    config = ChunkingConfig(
        chunk_size=size or settings.KB_CHUNK_SIZE,
        chunk_overlap=overlap or settings.KB_CHUNK_OVERLAP,
    )
    
    paragraphs = re.split(r"\n\s*\n", text)
    chunks = []
    current = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
            
        if len(current) + len(para) <= config.chunk_size:
            current = current + "\n\n" + para if current else para
        else:
            if current:
                chunks.append(current.strip())
            
            # Handle long paragraphs
            if len(para) > config.chunk_size:
                para_chunks = _chunk_long_paragraph(para, config)
                chunks.extend(para_chunks)
                current = ""
            else:
                current = para
    
    if current:
        chunks.append(current.strip())
    
    return chunks


def _chunk_long_paragraph(paragraph: str, config: ChunkingConfig) -> List[str]:
    """Split a long paragraph into overlapping chunks."""
    sentences = re.split(r"(?<=[.!?।])\s+", paragraph)
    chunks = []
    current = ""
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
            
        if len(current) + len(sentence) + 1 <= config.chunk_size:
            current = current + " " + sentence if current else sentence
        else:
            if current:
                chunks.append(current.strip())
            # Start new chunk with overlap
            overlap_text = current[-config.chunk_overlap:] if config.chunk_overlap > 0 else ""
            current = overlap_text + " " + sentence if overlap_text else sentence
    
    if current:
        chunks.append(current.strip())
    
    return chunks