import asyncio
from unittest.mock import MagicMock, patch

import pytest

from backend.services.tts import EdgeTTSProvider, OpenAITTSProvider


def test_openai_tts_missing_api_key():
    async def _test():
        provider = OpenAITTSProvider(api_key="")
        with pytest.raises(ValueError, match="TTS_API_KEY is required"):
            await provider.synthesize("Hello")

    asyncio.run(_test())


def test_edge_tts_synthesize_mock():
    async def _test():
        provider = EdgeTTSProvider(default_voice="en-US-EmmaNeural")

        async def mock_stream():
            yield {"type": "audio", "data": b"mock_mp3_chunk_1"}
            yield {"type": "audio", "data": b"mock_mp3_chunk_2"}

        mock_communicate = MagicMock()
        mock_communicate.stream = mock_stream

        with patch("edge_tts.Communicate", return_value=mock_communicate):
            result = await provider.synthesize("Test text")
            assert result == b"mock_mp3_chunk_1mock_mp3_chunk_2"

    asyncio.run(_test())
