import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.services.stt import GroqSTTProvider


def test_groq_stt_transcribe_success():
    async def _test():
        provider = GroqSTTProvider(api_key="gsk_dummy_test_key")

        mock_transcription = MagicMock()
        mock_transcription.text = "Hello world from Groq"

        mock_client = MagicMock()
        mock_client.audio.transcriptions.create = AsyncMock(return_value=mock_transcription)

        with patch.object(provider, "_client", mock_client):
            result = await provider.transcribe(b"dummy_bytes", "audio.webm")
            assert result == "Hello world from Groq"
            mock_client.audio.transcriptions.create.assert_awaited_once()

    asyncio.run(_test())


def test_groq_stt_missing_api_key():
    provider = GroqSTTProvider(api_key="")
    with pytest.raises(ValueError, match="GROQ_API_KEY is not set"):
        _ = provider.client
