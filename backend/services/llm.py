from abc import ABC, abstractmethod
from typing import List, Dict, Optional
import httpx
from backend.config import settings


class LLMProvider(ABC):
    """Abstract Base Class for LLM providers."""

    @abstractmethod
    async def generate(self, messages: List[Dict[str, str]]) -> str:
        """Generate response given a list of chat messages."""
        pass


class OpenAILikeLLMProvider(LLMProvider):
    """
    OpenAI-compatible LLM provider.
    Works seamlessly with Groq, OpenAI, Together AI, Ollama, and any OpenAI-compatible API.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ):
        self.api_key = api_key or settings.LLM_API_KEY
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.model = model or settings.LLM_MODEL
        self.system_prompt = system_prompt or settings.SYSTEM_PROMPT

    def _prepare_messages(self, messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """Prepares and truncates conversation history to prevent unbounded growth."""
        # Limit history to the last N turns
        max_messages = settings.MAX_HISTORY_TURNS * 2
        truncated = messages[-max_messages:] if len(messages) > max_messages else list(messages)

        # Ensure system prompt is at the beginning (only if not already present)
        if not truncated or truncated[0].get("role") != "system":
            truncated.insert(0, {"role": "system", "content": self.system_prompt})

        return truncated

    async def generate(self, messages: List[Dict[str, str]], system_prompt: Optional[str] = None) -> str:
        """
        Generate response from messages.

        Args:
            messages: List of chat messages (may already include system prompt)
            system_prompt: Optional override for system prompt (if messages don't include it)
        """
        if not self.api_key and "localhost" not in self.base_url:
            raise ValueError(
                "LLM_API_KEY / GROQ_API_KEY is not set. Please add it to your .env file."
            )

        # Prepare messages - if system_prompt is provided, ensure it's included
        if system_prompt:
            # Check if messages already have a system prompt
            if not messages or messages[0].get("role") != "system":
                messages = [{"role": "system", "content": system_prompt}] + list(messages)
            else:
                # Replace existing system prompt
                messages[0]["content"] = system_prompt

        full_messages = self._prepare_messages(messages)
        endpoint = f"{self.base_url}/chat/completions"

        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": full_messages,
            "temperature": 0.6,
            "max_tokens": 300,  # Keeps voice responses concise and low-latency
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(endpoint, json=payload, headers=headers)
            if response.status_code != 200:
                raise RuntimeError(
                    f"LLM API returned error {response.status_code}: {response.text}"
                )

            data = response.json()
            return data["choices"][0]["message"]["content"].strip()


def get_llm_provider() -> LLMProvider:
    """Factory function returning the configured LLM provider."""
    return OpenAILikeLLMProvider()
