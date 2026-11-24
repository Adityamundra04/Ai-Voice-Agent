"""
Sentence Transformers embedding provider using all-MiniLM-L6-v2.
"""
import asyncio
import logging
from typing import List, Optional
import threading

from backend.services.rag.embedding.interface import (
    EmbeddingProvider,
    EmbeddingModelInfo,
    EmbeddingResult,
    EmbeddingProviderError,
    EmbeddingProviderUnavailableError,
    EmbeddingDimensionError,
)

logger = logging.getLogger(__name__)


class SentenceTransformersProvider(EmbeddingProvider):
    """
    Embedding provider using sentence-transformers/all-MiniLM-L6-v2.
    
    Model: sentence-transformers/all-MiniLM-L6-v2
    Dimensions: 384
    Max tokens: 256
    Language support: 50+ languages including Hindi and English
    """
    
    # Model configuration
    MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
    DIMENSIONS = 384
    MAX_TOKENS = 256
    
    # Class-level model cache (singleton pattern)
    _model = None
    _model_lock = threading.Lock()
    _model_loading = False
    _load_error: Optional[Exception] = None
    
    def __init__(self, device: Optional[str] = None):
        """
        Initialize the provider.
        
        Args:
            device: Device to run model on ('cpu', 'cuda', 'mps', or None for auto)
        """
        self.device = device
        self._model = None
    
    @property
    def model_info(self) -> EmbeddingModelInfo:
        return EmbeddingModelInfo(
            name=self.MODEL_NAME,
            dimensions=self.DIMENSIONS,
            max_tokens=self.MAX_TOKENS,
            supports_batching=True,
        )
    
    def _load_model(self):
        """Load the sentence-transformers model (thread-safe singleton)."""
        with self._model_lock:
            if self._model is not None:
                return self._model
            
            if self._model_loading:
                # Another thread is loading, wait for it
                while self._model_loading:
                    import time
                    time.sleep(0.1)
                if self._model is not None:
                    return self._model
                if self._load_error:
                    raise self._load_error
            
            self._model_loading = True
            try:
                from sentence_transformers import SentenceTransformer
                import torch
                
                # Determine device
                if self.device:
                    device = self.device
                elif torch.cuda.is_available():
                    device = "cuda"
                elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                    device = "mps"
                else:
                    device = "cpu"
                
                logger.info(f"Loading sentence-transformers model on {device}: all-MiniLM-L6-v2")
                
                model = SentenceTransformer("all-MiniLM-L6-v2", device=device)
                model.max_seq_length = 256  # Match model's max tokens
                
                self._model = model
                self._load_error = None
                logger.info("Model loaded successfully")
                return model
                
            except Exception as e:
                self._load_error = e
                logger.error(f"Failed to load sentence-transformers model: {e}")
                raise EmbeddingProviderUnavailableError(f"Failed to load embedding model: {e}")
            finally:
                self._model_loading = False
    
    @property
    def model(self):
        """Lazy-load model on first access."""
        if self._model is None:
            self._load_model()
        return self._model
    
    async def embed(self, texts: List[str]) -> EmbeddingResult:
        """
        Generate embeddings for a list of texts.
        
        Args:
            texts: List of text strings to embed
            
        Returns:
            EmbeddingResult with embeddings and metadata
        """
        self.validate_input(texts)
        
        # Run inference in thread pool to avoid blocking event loop
        loop = asyncio.get_event_loop()
        embeddings = await loop.run_in_executor(
            None, 
            self._embed_sync, 
            texts
        )
        
        # Validate dimensions
        if not self.validate_dimensions(embeddings):
            raise EmbeddingDimensionError(
                f"Generated embeddings have incorrect dimensions. "
                f"Expected {self.DIMENSIONS}, got {[len(e) for e in embeddings[:3]]}"
            )
        
        # Estimate token count (rough approximation)
        total_chars = sum(len(t) for t in texts)
        estimated_tokens = sum(len(t.split()) for t in texts)
        
        return EmbeddingResult(
            embeddings=embeddings,
            model_name=self.MODEL_NAME,
            dimensions=self.DIMENSIONS,
            token_count=estimated_tokens,
        )
    
    def _embed_sync(self, texts: List[str]) -> List[List[float]]:
        """Synchronous embedding generation (run in thread pool)."""
        # sentence-transformers handles batching internally
        embeddings = self.model.encode(
            texts,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,  # Normalize for cosine similarity
        )
        # Convert numpy array to list of lists
        return embeddings.tolist()
    
    async def embed_single(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        result = await self.embed([text])
        return result.embeddings[0]
    
    async def health_check(self) -> bool:
        """Check if the provider is healthy and ready."""
        try:
            # Try to load model and do a quick test embedding
            _ = self.model
            test_result = await self.embed_single("health check")
            return len(test_result) == self.DIMENSIONS
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


# Factory function for easy instantiation
def create_sentence_transformers_provider(device: Optional[str] = None) -> SentenceTransformersProvider:
    """Create a sentence-transformers embedding provider."""
    return SentenceTransformersProvider(device=device)