from abc import ABC, abstractmethod
from typing import Optional
from groq import AsyncGroq
from backend.config import settings


class STTProvider(ABC):
    """Abstract Base Class for Speech-to-Text providers."""

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes, filename: str = "audio.webm") -> str:
        """Transcribe audio bytes into text."""
        pass


class GroqSTTProvider(STTProvider):
    """Speech-to-Text provider utilizing Groq Whisper models."""

    def __init__(self, api_key: Optional[str] = None, model: str = "whisper-large-v3-turbo"):
        self.api_key = api_key or settings.GROQ_API_KEY
        self.model = model
        self._client: Optional[AsyncGroq] = None

    @property
    def client(self) -> AsyncGroq:
        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. Please add GROQ_API_KEY to your .env file."
            )
        if self._client is None:
            self._client = AsyncGroq(api_key=self.api_key)
        return self._client

    async def transcribe(self, audio_bytes: bytes, filename: str = "audio.webm") -> str:
        client = self.client
        # Groq SDK accepts (filename, bytes) directly in memory
        transcription = await client.audio.transcriptions.create(
            file=(filename, audio_bytes),
            model=self.model,
            response_format="json",
        )
        return (transcription.text or "").strip()


def get_stt_provider() -> STTProvider:
    """Factory function to get the configured STT provider."""
    return GroqSTTProvider()
