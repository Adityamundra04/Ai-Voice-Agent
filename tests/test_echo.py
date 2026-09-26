from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_echo_valid_audio():
    sample_bytes = b"\x1a\x45\xdf\xa3dummy-audio-bytes"
    response = client.post(
        "/echo",
        content=sample_bytes,
        headers={"Content-Type": "audio/webm"},
    )
    assert response.status_code == 200
    assert response.content == sample_bytes
    assert "audio/webm" in response.headers.get("content-type", "")


def test_echo_empty_audio_returns_400():
    response = client.post(
        "/echo",
        content=b"",
        headers={"Content-Type": "audio/webm"},
    )
    assert response.status_code == 400
    assert "Audio file is missing or empty" in response.json().get("detail", "")
