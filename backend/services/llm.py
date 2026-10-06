import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx

from backend.config import settings
from backend.pipeline.prompts import get_system_prompt

# One HTTP client for the whole app: reuses connections, which saves
# ~100-300 ms per request compared with opening a new client each time.
_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECS)
    return _http_client


async def close_http_client() -> None:
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


class LLMProvider(ABC):
    """Abstract Base Class for LLM providers."""

    @abstractmethod
    async def generate(self, messages: list[dict[str, str]]) -> str:
        """Generate response given a list of chat messages."""

    async def stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        """Yield the reply in pieces. Default: one piece (providers override)."""
        yield await self.generate(messages)


class OpenAILikeLLMProvider(LLMProvider):
    """
    OpenAI-compatible LLM provider.
    Works with Groq, OpenAI, Together AI, Ollama and any OpenAI-compatible API.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        system_prompt: str | None = None,
    ):
        self.api_key = settings.llm_api_key if api_key is None else api_key
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.model = model or settings.LLM_MODEL
        self.system_prompt = system_prompt or get_system_prompt()

    def _prepare_messages(self, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        """Keep the system prompt plus the last MAX_HISTORY_TURNS turns."""
        system = None
        rest = list(messages)
        if rest and rest[0].get("role") == "system":
            system = rest.pop(0)

        max_messages = settings.MAX_HISTORY_TURNS * 2
        if len(rest) > max_messages:
            rest = rest[-max_messages:]

        system = system or {"role": "system", "content": self.system_prompt}
        return [system] + rest

    def _request(self, messages: list[dict[str, str]], system_prompt: str | None, stream: bool):
        if not self.api_key and "localhost" not in self.base_url:
            raise ValueError(
                "LLM_API_KEY / GROQ_API_KEY is not set. Please add it to your .env file."
            )
        if system_prompt:
            messages = [m for m in messages if m.get("role") != "system"]
            messages = [{"role": "system", "content": system_prompt}] + messages

        payload = {
            "model": self.model,
            "messages": self._prepare_messages(messages),
            "temperature": settings.LLM_TEMPERATURE,
            "max_tokens": settings.LLM_MAX_TOKENS,
        }
        if stream:
            payload["stream"] = True
        if "gpt-oss" in self.model and settings.LLM_REASONING_EFFORT:
            # reasoning models think before answering; "low" keeps the delay small
            payload["reasoning_effort"] = settings.LLM_REASONING_EFFORT
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return f"{self.base_url}/chat/completions", payload, headers

    async def generate(
        self, messages: list[dict[str, str]], system_prompt: str | None = None
    ) -> str:
        url, payload, headers = self._request(messages, system_prompt, stream=False)
        response = await get_http_client().post(url, json=payload, headers=headers)
        if response.status_code != 200:
            raise RuntimeError(f"LLM API returned error {response.status_code}: {response.text}")
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()

    async def stream(
        self, messages: list[dict[str, str]], system_prompt: str | None = None
    ) -> AsyncIterator[str]:
        """Server-sent events from the OpenAI-compatible API, yielding text deltas."""
        url, payload, headers = self._request(messages, system_prompt, stream=True)
        async with get_http_client().stream("POST", url, json=payload, headers=headers) as r:
            if r.status_code != 200:
                body = (await r.aread()).decode(errors="replace")
                raise RuntimeError(f"LLM API returned error {r.status_code}: {body}")
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                delta = json.loads(data)["choices"][0].get("delta", {}).get("content")
                if delta:
                    yield delta


def get_llm_provider() -> LLMProvider:
    """Factory function returning the configured LLM provider."""
    return OpenAILikeLLMProvider()
