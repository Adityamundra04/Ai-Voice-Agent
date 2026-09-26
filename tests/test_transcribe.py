from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_transcribe_empty_audio_returns_400():
    response = client.post("/transcribe", content=b"")
    assert response.status_code == 400
    assert "Audio file is missing or empty" in response.json().get("detail", "")


def test_transcribe_success_structure():
    mock_result = {
        "text": "Hello, this is a test.",
        "language": "en",
        "language_probability": 0.98,
    }

    with patch("app.main.transcribe_audio", return_value=mock_result):
        response = client.post(
            "/transcribe",
            content=b"dummy-audio-bytes",
            headers={"Content-Type": "audio/webm"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["text"] == "Hello, this is a test."
        assert data["language"] == "en"
        assert data["language_probability"] == 0.98
