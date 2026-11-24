"""
Page-aware chunking implementation.

Preserves page boundaries, paragraph structure, and section metadata
while creating overlapping chunks suitable for embedding and retrieval.
"""
import re
import hashlib
from typing import List, Optional, List as ListType
from dataclasses import dataclass

from backend.services.rag.chunking.base import (
    ChunkingConfig,
    Chunk,
    PageMetadata,
    ChunkingStrategy,
)


@dataclass
class ChunkingResult:
    """Result of chunking operation."""
    chunks: List[Chunk]
    total_chunks: int
    total_chars: int
    avg_chunk_size: float
    pages_processed: int


def compute_content_hash(text: str) -> str:
    """Compute SHA-256 hash of content for deduplication."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:64]


def count_tokens(text: str) -> int:
    """Rough token count estimation (words * 1.3 for subwords)."""
    words = len(text.split())
    return int(words * 1.3)


def split_into_paragraphs(text: str) -> List[str]:
    """Split text into paragraphs preserving structure."""
    # Split on double newlines or more
    paragraphs = re.split(r"\n\s*\n", text)
    # Clean up each paragraph
    return [p.strip() for p in paragraphs if p.strip()]


def split_into_sentences(text: str) -> List[str]:
    """Split text into sentences (handles Hindi and English)."""
    # Split on sentence boundaries (., !, ?, ।)
    # Keep the delimiter with the sentence
    sentences = re.split(r"(?<=[.!?।])\s+", text)
    return [s.strip() for s in sentences if s.strip()]


def chunk_paragraph(
    paragraph: str,
    config: ChunkingConfig,
    chunk_index: int,
    current_hash: str = "",
) -> List[Chunk]:
    """
    Chunk a single paragraph into overlapping chunks.
    Preserves sentence boundaries where possible.
    """
    chunks = []
    para_len = len(paragraph)
    
    if para_len <= config.chunk_size:
        # Paragraph fits in one chunk
        chunk = Chunk(
            text=paragraph,
            chunk_index=chunk_index,
            token_count=count_tokens(paragraph),
            content_hash=compute_content_hash(paragraph),
        )
        return [chunk]
    
    # Split long paragraph into sentences
    sentences = split_into_sentences(paragraph)
    current_chunk = ""
    chunks = []
    
    for sentence in sentences:
        # Check if adding this sentence would exceed chunk size
        if current_chunk and len(current_chunk) + len(sentence) + 1 > config.chunk_size:
            # Save current chunk
            chunk = Chunk(
                text=current_chunk.strip(),
                chunk_index=chunk_index,
                token_count=count_tokens(current_chunk),
                content_hash=compute_content_hash(current_chunk),
            )
            chunks.append(chunk)
            chunk_index += 1
            
            # Start new chunk with overlap
            overlap_text = current_chunk[-config.chunk_overlap:] if config.chunk_overlap > 0 else ""
            current_chunk = overlap_text + " " + sentence if overlap_text else sentence
        else:
            # Add sentence to current chunk
            current_chunk = current_chunk + " " + sentence if current_chunk else sentence
    
    # Don't forget the last chunk
    if current_chunk.strip():
        chunk = Chunk(
            text=current_chunk.strip(),
            chunk_index=chunk_index,
            token_count=count_tokens(current_chunk),
            content_hash=compute_content_hash(current_chunk),
        )
        chunks.append(chunk)
    
    return chunks


def chunk_text_with_metadata(
    text: str,
    filename: str,
    page_metadata: Optional[List[dict]] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> List[dict]:
    """
    Chunk text with page metadata preservation.
    
    This is the main entry point for chunking with page awareness.
    """
    config = ChunkingConfig(
        strategy=ChunkingStrategy.PAGE_AWARE,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    
    # Parse page metadata if provided
    pages = []
    if page_metadata:
        for pm in page_metadata:
            pages.append({
                "page_number": pm.get("page_number", 1),
                "text": pm.get("text", ""),
                "tables": pm.get("tables", []),
                "images": pm.get("images", []),
            })
    else:
        # Single page fallback
        pages.append({
            "page_number": 1,
            "text": text,
            "tables": [],
            "images": [],
        })
    
    # Process each page
    all_chunks = []
    chunk_index = 0
    
    for page in pages:
        page_chunks = chunk_page(
            page_text=page["text"],
            page_number=page["page_number"],
            config=config,
            chunk_index=chunk_index,
        )
        
        # Add page metadata to chunks
        for chunk in page_chunks:
            chunk.page_number = page["page_number"]
            # page_end will be set after we know the range
        all_chunks.extend(page_chunks)
        chunk_index += len(page_chunks)
    
    # Set page_end for each chunk (the last page it appears on)
    for i, chunk in enumerate(all_chunks):
        if i + 1 < len(all_chunks):
            chunk.page_end = all_chunks[i + 1].page_number
        else:
            chunk.page_end = chunk.page_number
    
    # Convert to dict format for pipeline compatibility
    result = []
    for chunk in all_chunks:
        result.append({
            "text": chunk.text,
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
            "page_end": chunk.page_end,
            "section_title": chunk.section_title,
            "heading_path": chunk.heading_path,
            "content_hash": chunk.content_hash,
        })
    
    return result


def chunk_page(
    page_text: str,
    page_number: int,
    config: ChunkingConfig,
    chunk_index: int = 0,
) -> List[Chunk]:
    """
    Chunk a single page's text preserving paragraph boundaries.
    """
    chunks = []
    current_index = chunk_index
    
    # Split into paragraphs
    paragraphs = split_into_paragraphs(page_text)
    
    for para in paragraphs:
        if not para.strip():
            continue
            
        para_chunks = chunk_paragraph(
            paragraph=para,
            config=config,
            chunk_index=current_index,
        )
        
        # Add page metadata to all chunks from this paragraph
        for chunk in para_chunks:
            chunk.page_number = chunk.page_number or 0  # Will be set by caller
        chunks.extend(para_chunks)
        current_index += len(para_chunks)
    
    return chunks


def chunk_text_with_page_awareness(
    text: str,
    filename: str,
    page_metadata: Optional[List[dict]] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> List[dict]:
    """
    Main entry point for page-aware chunking.
    
    Returns list of dicts with chunk data and metadata.
    """
    return chunk_text_with_metadata(
        text=text,
        filename=filename,
        page_metadata=page_metadata,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


# For backward compatibility with existing code
def chunk_text(text: str, size: int = None, overlap: int = None) -> List[str]:
    """
    Simple chunking function (backward compatible).
    """
    config = ChunkingConfig(
        chunk_size=size or 800,
        chunk_overlap=overlap or 100,
    )
    
    paragraphs = split_into_paragraphs(text)
    chunks = []
    current = ""
    
    for para in paragraphs:
        if len(current) + len(para) <= config.chunk_size:
            current = current + "\n\n" + para if current else para
        else:
            if current:
                chunks.append(current.strip())
            # Handle long paragraphs
            if len(para) > config.chunk_size:
                para_chunks = chunk_paragraph(para, config, 0)
                chunks.extend([c.text for c in para_chunks])
                current = ""
            else:
                current = para
    
    if current:
        chunks.append(current.strip())
    
    return chunks