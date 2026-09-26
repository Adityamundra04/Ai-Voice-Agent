import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from backend.services.llm import OpenAILikeLLMProvider


def test_llm_generate_success():
    async def _test():
        provider = OpenAILikeLLMProvider(
            api_key="dummy_key",
            base_url="https://api.groq.com/openai/v1",
            model="llama-3.3-70b-versatile",
        )

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [
                {"message": {"content": "Hello! How can I help you today?"}}
            ]
        }

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            messages = [{"role": "user", "content": "Hi"}]
            result = await provider.generate(messages)

            assert result == "Hello! How can I help you today?"
            mock_post.assert_awaited_once()

    asyncio.run(_test())


def test_llm_message_history_pruning():
    provider = OpenAILikeLLMProvider(api_key="test")
    many_messages = [{"role": "user", "content": f"msg {i}"} for i in range(50)]
    prepared = provider._prepare_messages(many_messages)

    # First message should always be the system prompt
    assert prepared[0]["role"] == "system"
    # Should not exceed system prompt + MAX_HISTORY_TURNS * 2
    assert len(prepared) <= 21
