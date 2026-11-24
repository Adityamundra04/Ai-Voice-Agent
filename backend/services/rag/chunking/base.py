"""
Base chunking configuration and data structures.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum


class ChunkingStrategy(str, Enum):
    """Supported chunking strategies."""
    PARAGRAPH = "paragraph"
    SENTENCE = "sentence"
    FIXED_SIZE = "fixed_size"
    SEMANTIC = "semantic"
    PAGE_AWARE = "page_aware"


@dataclass
class ChunkingConfig:
    """Configuration for text chunking."""
    strategy: ChunkingStrategy = ChunkingStrategy.PAGE_AWARE
    chunk_size: int = 800
    chunk_overlap: int = 100
    min_chunk_size: int = 50
    max_chunk_size: int = 2000
    preserve_paragraphs: bool = True
    preserve_sentences: bool = True
    preserve_page_boundaries: bool = True
    
    def to_dict(self) -> dict:
        return {
            "strategy": self.strategy.value,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "min_chunk_size": self.min_chunk_size,
            "max_chunk_size": self.max_chunk_size,
            "preserve_paragraphs": self.preserve_paragraphs,
            "preserve_sentences": self.preserve_sentences,
            "preserve_page_boundaries": self.preserve_page_boundaries,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "ChunkingConfig":
        return cls(
            strategy=ChunkingStrategy(data.get("strategy", "page_aware")),
            chunk_size=data.get("chunk_size", 800),
            chunk_overlap=data.get("chunk_overlap", 100),
            min_chunk_size=data.get("min_chunk_size", 50),
            max_chunk_size=data.get("max_chunk_size", 2000),
            preserve_paragraphs=data.get("preserve_paragraphs", True),
            preserve_sentences=data.get("preserve_sentences", True),
            preserve_page_boundaries=data.get("preserve_page_boundaries", True),
        )
    
    def validate(self) -> List[str]:
        """Validate configuration and return list of errors."""
        errors = []
        if self.chunk_size <= 0:
            errors.append("chunk_size must be positive")
        if self.chunk_overlap < 0:
            errors.append("chunk_overlap must be non-negative")
        if self.chunk_overlap >= self.chunk_size:
            errors.append("chunk_overlap must be less than chunk_size")
        if self.min_chunk_size <= 0:
            errors.append("min_chunk_size must be positive")
        if self.max_chunk_size < self.min_chunk_size:
            errors.append("max_chunk_size must be >= min_chunk_size")
        return errors


@dataclass
class Chunk:
    """A text chunk with metadata."""
    text: str
    chunk_index: int
    page_number: Optional[int] = None
    page_end: Optional[int] = None
    section_title: Optional[str] = None
    heading_path: Optional[List[str]] = None
    token_count: int = 0
    content_hash: str = ""
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "chunk_index": self.chunk_index,
            "page_number": self.page_number,
            "page_end": self.page_end,
            "section_title": self.section_title,
            "heading_path": self.heading_path,
            "token_count": self.token_count,
            "content_hash": self.content_hash,
        }
    
    @property
    def char_count(self) -> int:
        return len(self.text)


@dataclass
class PageMetadata:
    """Metadata for a single page."""
    page_number: int
    text: str
    char_start: int
    char_end: int
    tables: List[Dict[str, Any]] = field(default_factory=list)
    images: List[Dict[str, Any]] = field(default_factory=list)