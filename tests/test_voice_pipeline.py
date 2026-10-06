from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_process_voice_missing_audio():
    # Empty file
    response = client.post(
        "/api/voice/process",
        files={"file": ("test.webm", b"", "audio/webm")},
    )
    assert response.status_code == 400
    assert "Audio file is missing or empty" in response.json()["error"]["message"]


def test_speak_empty_text():
    response = client.post("/api/voice/speak", json={"text": "   "})
    assert response.status_code == 400
    assert "Text cannot be empty" in response.json()["error"]["message"]


def test_complete_voice_pipeline_mocked():
    with patch("backend.routes.voice.get_stt_provider") as mock_stt_factory, \
         patch("backend.routes.voice.get_llm_provider") as mock_llm_factory, \
         patch("backend.routes.voice.get_tts_provider") as mock_tts_factory:

        # Mock STT
        mock_stt = AsyncMock()
        mock_stt.transcribe.return_value = "Hello, tell me a joke."
        mock_stt_factory.return_value = mock_stt

        # Mock LLM
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "Why did the chicken cross the road? To get to the other side!"
        mock_llm_factory.return_value = mock_llm

        # Mock TTS
        mock_tts = AsyncMock()
        mock_tts.synthesize.return_value = b"fake_mp3_bytes"
        mock_tts_factory.return_value = mock_tts

        response = client.post(
            "/api/voice/process",
            files={"file": ("recording.webm", b"valid_audio_bytes", "audio/webm")},
            data={"history": "[]", "conversation_id": "test-conv-123"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["transcript"] == "Hello, tell me a joke."
        assert "chicken cross the road" in data["response"]
        assert data["audio_base64"].startswith("data:audio/mp3;base64,")
        assert data["conversation_id"] == "test-conv-123"
        assert "latency" in data
        assert data["latency"]["total_ms"] >= 0
