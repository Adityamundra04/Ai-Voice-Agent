"""
Embedding provider abstraction for RAG system.
Provides a unified interface for different embedding models.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional
import numpy as np


@dataclass
class EmbeddingModelInfo:
    """Metadata about an embedding model."""
    name: str
    dimensions: int
    max_tokens: int
    supports_batching: bool = True


@dataclass
class EmbeddingResult:
    """Result of embedding generation."""
    embeddings: List[List[float]]
    model_name: str
    dimensions: int
    token_count: int = 0


class EmbeddingProvider(ABC):
    """Abstract base class for embedding providers."""
    
    @property
    @abstractmethod
    def model_info(self) -> EmbeddingModelInfo:
        """Return model metadata."""
        pass
    
    @abstractmethod
    async def embed(self, texts: List[str]) -> EmbeddingResult:
        """
        Generate embeddings for a list of texts.
        
        Args:
            texts: List of text strings to embed
            
        Returns:
            EmbeddingResult with embeddings and metadata
        """
        pass
    
    @abstractmethod
    async def embed_single(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Text string to embed
            
        Returns:
            List of floats representing the embedding vector
        """
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the provider is healthy and ready."""
        pass
    
    def validate_dimensions(self, embeddings: List[List[float]]) -> bool:
        """Validate that all embeddings have the correct dimensions."""
        expected = self.model_info.dimensions
        return all(len(emb) == expected for emb in embeddings)
    
    def validate_input(self, texts: List[str]) -> None:
        """Validate input texts before embedding."""
        if not texts:
            raise ValueError("Empty text list provided")
        for i, text in enumerate(texts):
            if not text or not text.strip():
                raise ValueError(f"Empty text at index {i}")
            if len(text) > self.model_info.max_tokens * 4:  # rough char estimate
                raise ValueError(f"Text at index {i} exceeds max token limit")


class EmbeddingProviderError(Exception):
    """Base exception for embedding provider errors."""
    pass


class EmbeddingDimensionError(EmbeddingProviderError):
    """Raised when embedding dimensions don't match expected."""
    pass


class EmbeddingProviderUnavailableError(EmbeddingProviderError):
    """Raised when provider is unavailable."""
    pass