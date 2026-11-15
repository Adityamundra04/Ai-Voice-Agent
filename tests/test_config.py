import pytest

from backend.config import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    # Ignore values from the real .env / environment so tests are predictable
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)


def make(**env):
    return Settings(_env_file=None, **env)


def test_defaults_are_safe():
    s = make()
    assert s.LLM_MODEL == "openai/gpt-oss-20b"
    assert s.RELAY_CHANNEL == "twilio_whatsapp"
    assert s.RELAY_TIMEOUT_SECS == 30


def test_llm_key_falls_back_to_groq_key():
    assert make(GROQ_API_KEY="g").llm_api_key == "g"
    assert make(GROQ_API_KEY="g", LLM_API_KEY="l").llm_api_key == "l"


def test_voice_follows_script_and_language():
    s = make(DEFAULT_LANGUAGE="en")
    assert s.voice_for_text("नमस्ते") == s.TTS_VOICE_HI
    assert s.voice_for_text("Hello") == s.TTS_VOICE_EN
    assert make(TTS_PROVIDER="google").voice_for("hi") == "hi-IN-Wavenet-A"


def test_missing_startup_settings_reported():
    assert set(make().missing_for_startup()) == {"GROQ_API_KEY", "SECRET_KEY"}
