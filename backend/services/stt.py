from abc import ABC, abstractmethod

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

    def __init__(self, api_key: str | None = None, model: str | None = None):
        # "is None" (not "or") so an explicit empty key stays empty
        self.api_key = settings.GROQ_API_KEY if api_key is None else api_key
        self.model = model or settings.STT_MODEL
        self.language = settings.STT_LANGUAGE or None
        self._client: AsyncGroq | None = None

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
        kwargs = {"language": self.language} if self.language else {}
        transcription = await client.audio.transcriptions.create(
            file=(filename, audio_bytes),
            model=self.model,
            response_format="json",
            **kwargs,
        )
        return (transcription.text or "").strip()


def get_stt_provider() -> STTProvider:
    """Factory function to get the configured STT provider."""
    return GroqSTTProvider()
