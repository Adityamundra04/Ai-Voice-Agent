"""
Embedding provider registry and factory.
Manages available embedding providers and model selection.
"""
from typing import Dict, List, Optional, Type
import logging

from backend.services.rag.embedding.interface import (
    EmbeddingProvider,
    EmbeddingModelInfo,
    EmbeddingProviderError,
    EmbeddingProviderUnavailableError,
)
from backend.services.rag.embedding.providers.sentence_transformers import (
    SentenceTransformersProvider,
    create_sentence_transformers_provider,
)

logger = logging.getLogger(__name__)


class EmbeddingModelRegistry:
    """
    Registry for embedding providers and models.
    Manages provider registration, model listing, and provider instantiation.
    """
    
    def __init__(self):
        self._providers: Dict[str, Type[EmbeddingProvider]] = {}
        self._instances: Dict[str, EmbeddingProvider] = {}
        self._default_provider: Optional[str] = None
        
        # Register built-in providers
        self.register_provider("sentence-transformers", SentenceTransformersProvider)
        self._default_provider = "sentence-transformers"
    
    def register_provider(self, name: str, provider_class: Type[EmbeddingProvider]) -> None:
        """Register an embedding provider class."""
        if name in self._providers:
            logger.warning(f"Overwriting existing provider: {name}")
        self._providers[name] = provider_class
        logger.info(f"Registered embedding provider: {name}")
    
    def unregister_provider(self, name: str) -> None:
        """Unregister a provider."""
        if name in self._providers:
            del self._providers[name]
            # Also remove any cached instances
            self._instances.pop(name, None)
            logger.info(f"Unregistered embedding provider: {name}")
    
    def list_providers(self) -> List[str]:
        """List all registered provider names."""
        return list(self._providers.keys())
    
    def get_provider_info(self, name: str) -> Optional[dict]:
        """Get information about a provider without instantiating it."""
        if name not in self._providers:
            return None
        
        # Create a temporary instance to get model info
        try:
            if name == "sentence-transformers":
                provider = SentenceTransformersProvider()
                info = provider.model_info
                return {
                    "name": name,
                    "model_name": info.name,
                    "dimensions": info.dimensions,
                    "max_tokens": info.max_tokens,
                    "supports_batching": info.supports_batching,
                }
        except Exception as e:
            logger.error(f"Failed to get provider info for {name}: {e}")
        
        return None
    
    def list_models(self) -> List[dict]:
        """List all available models with their info."""
        models = []
        for name in self._providers:
            info = self.get_provider_info(name)
            if info:
                models.append(info)
        return models
    
    def get_provider(self, name: Optional[str] = None) -> EmbeddingProvider:
        """
        Get or create a provider instance.
        
        Args:
            name: Provider name (uses default if None)
            
        Returns:
            EmbeddingProvider instance
            
        Raises:
            EmbeddingProviderUnavailableError: If provider not found or unavailable
        """
        name = name or self._default_provider
        
        if name not in self._providers:
            raise EmbeddingProviderUnavailableError(
                f"Unknown embedding provider: {name}. "
                f"Available: {list(self._providers.keys())}"
            )
        
        # Return cached instance if available
        if name in self._instances:
            return self._instances[name]
        
        # Create new instance
        try:
            if name == "sentence-transformers":
                provider = create_sentence_transformers_provider()
            else:
                provider_class = self._providers[name]
                provider = provider_class()
            
            # Cache the instance
            self._instances[name] = provider
            logger.info(f"Created embedding provider instance: {name}")
            return provider
            
        except Exception as e:
            logger.error(f"Failed to create provider {name}: {e}")
            raise EmbeddingProviderUnavailableError(
                f"Failed to create provider {name}: {e}"
            )
    
    def set_default_provider(self, name: str) -> None:
        """Set the default provider."""
        if name not in self._providers:
            raise EmbeddingProviderError(f"Unknown provider: {name}")
        self._default_provider = name
        logger.info(f"Default embedding provider set to: {name}")
    
    def clear_cache(self) -> None:
        """Clear cached provider instances."""
        self._instances.clear()
        logger.info("Cleared embedding provider cache")


# Global registry instance
_registry: Optional["EmbeddingModelRegistry"] = None


def get_embedding_registry() -> EmbeddingModelRegistry:
    """Get the global embedding model registry."""
    global _registry
    if _registry is None:
        _registry = EmbeddingModelRegistry()
    return _registry


def get_embedding_provider(name: Optional[str] = None) -> "EmbeddingProvider":
    """
    Get an embedding provider instance.
    
    Args:
        name: Provider name (uses default if None)
        
    Returns:
        EmbeddingProvider instance
    """
    return get_embedding_registry().get_provider(name)