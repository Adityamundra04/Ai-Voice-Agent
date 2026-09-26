import io
from abc import ABC, abstractmethod
from typing import Optional
import httpx
from backend.config import settings


class TTSProvider(ABC):
    """Abstract Base Class for Text-to-Speech providers."""

    @abstractmethod
    async def synthesize(self, text: str, voice: Optional[str] = None) -> bytes:
        """Synthesizes text into audio bytes (audio/mpeg)."""
        pass


class EdgeTTSProvider(TTSProvider):
    """
    High-quality Microsoft Edge Neural TTS provider.
    Requires no API keys, runs natively and asynchronously, producing natural audio.
    """

    def __init__(self, default_voice: Optional[str] = None):
        self.default_voice = default_voice or settings.TTS_VOICE

    async def synthesize(self, text: str, voice: Optional[str] = None) -> bytes:
        import edge_tts

        selected_voice = voice or self.default_voice
        communicate = edge_tts.Communicate(text, selected_voice)
        audio_buffer = io.BytesIO()

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.write(chunk["data"])

        return audio_buffer.getvalue()


class OpenAITTSProvider(TTSProvider):
    """OpenAI-compatible Text-to-Speech provider."""

    def __init__(self, api_key: Optional[str] = None, model: str = "tts-1"):
        self.api_key = api_key or settings.TTS_API_KEY
        self.model = model

    async def synthesize(self, text: str, voice: Optional[str] = None) -> bytes:
        if not self.api_key:
            raise ValueError(
                "TTS_API_KEY is required for OpenAI TTS provider. Please set it in your .env."
            )

        endpoint = "https://api.openai.com/v1/audio/speech"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "input": text,
            "voice": voice or "alloy",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(endpoint, json=payload, headers=headers)
            if response.status_code != 200:
                raise RuntimeError(
                    f"OpenAI TTS API returned error {response.status_code}: {response.text}"
                )
            return response.content


def get_tts_provider() -> TTSProvider:
    """Factory function returning the configured TTS provider."""
    provider_name = settings.TTS_PROVIDER.lower().strip()
    if provider_name == "openai":
        return OpenAITTSProvider()
    return EdgeTTSProvider()
