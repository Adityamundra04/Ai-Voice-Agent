import io
from abc import ABC, abstractmethod

import httpx

from backend.config import settings


class TTSProvider(ABC):
    """Abstract Base Class for Text-to-Speech providers."""

    @abstractmethod
    async def synthesize(self, text: str, voice: str | None = None) -> bytes:
        """Synthesizes text into audio bytes (audio/mpeg)."""
        pass


class EdgeTTSProvider(TTSProvider):
    """
    High-quality Microsoft Edge Neural TTS provider.
    Requires no API keys, runs natively and asynchronously, producing natural audio.
    """

    def __init__(self, default_voice: str | None = None):
        # Empty = choose per text: Hindi voice for Devanagari, else DEFAULT_LANGUAGE
        self.default_voice = default_voice or settings.TTS_VOICE

    async def synthesize(self, text: str, voice: str | None = None) -> bytes:
        import edge_tts

        selected_voice = voice or self.default_voice or settings.voice_for_text(text)
        communicate = edge_tts.Communicate(text, selected_voice)
        audio_buffer = io.BytesIO()

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.write(chunk["data"])

        return audio_buffer.getvalue()


class OpenAITTSProvider(TTSProvider):
    """OpenAI-compatible Text-to-Speech provider."""

    def __init__(self, api_key: str | None = None, model: str = "tts-1"):
        self.api_key = settings.TTS_API_KEY if api_key is None else api_key
        self.model = model

    async def synthesize(self, text: str, voice: str | None = None) -> bytes:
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


class GoogleTTSProvider(TTSProvider):
    """Google Cloud Text-to-Speech (WaveNet), signed in with a service account. 4M chars/month free."""

    SCOPE = "https://www.googleapis.com/auth/cloud-platform"
    URL = "https://texttospeech.googleapis.com/v1/text:synthesize"

    def __init__(self):
        from backend.services.google_auth import ServiceAccountAuth, load_service_account

        sa = load_service_account(settings.GOOGLE_TTS_CREDENTIALS or settings.GOOGLE_SERVICE_ACCOUNT_FILE)
        if not sa:
            raise ValueError("Google TTS needs GOOGLE_TTS_CREDENTIALS (or GOOGLE_SERVICE_ACCOUNT_FILE)")
        self.auth = ServiceAccountAuth(sa, self.SCOPE)

    async def synthesize(self, text: str, voice: str | None = None) -> bytes:
        import base64

        from backend.services.llm import get_http_client

        is_google_voice = bool(voice) and any(k in voice for k in ("-Wavenet-", "-Standard-", "-Neural2-", "-Chirp"))
        name = voice if is_google_voice else google_voice_for_text(text)  # Edge names don't work here
        body = {"input": {"text": text}, "voice": {"languageCode": name[:5], "name": name},
                "audioConfig": {"audioEncoding": "MP3"}}
        r = await get_http_client().post(self.URL, json=body,
                                         headers={"Authorization": f"Bearer {await self.auth.token()}"})
        if r.status_code != 200:
            raise RuntimeError(f"Google TTS error {r.status_code}: {r.text[:200]}")
        return base64.b64decode(r.json()["audioContent"])


_google: GoogleTTSProvider | None = None


def google_voice_for_text(text: str) -> str:
    """Google voice for a text: the Hindi voice for Devanagari script, else the English one."""
    from backend.config import DEVANAGARI_END, DEVANAGARI_START

    if any(DEVANAGARI_START <= ch <= DEVANAGARI_END for ch in text):
        return settings.GOOGLE_TTS_VOICE_HI
    return settings.GOOGLE_TTS_VOICE_EN


# Edge is free but Microsoft sometimes rejects it (HTTP 403). After a failure we skip it for a while.
_edge_down_until = 0.0
EDGE_PAUSE_SECS = 600


def mark_failed(provider: "TTSProvider") -> None:
    global _edge_down_until
    if isinstance(provider, EdgeTTSProvider):
        import time

        _edge_down_until = time.monotonic() + EDGE_PAUSE_SECS


def edge_down() -> bool:
    import time

    return time.monotonic() < _edge_down_until


def google_backup() -> "GoogleTTSProvider | None":
    """Google voices as a backup, if a Google key file exists (needs the Text-to-Speech API enabled)."""
    global _google
    if _google is None:
        try:
            _google = GoogleTTSProvider()
        except Exception:
            return None
    return _google


def backup_providers(primary: "TTSProvider") -> list["TTSProvider"]:
    """Voices to try when `primary` fails: Edge for a paid voice, Google for Edge."""
    if isinstance(primary, EdgeTTSProvider):
        backup = google_backup()
        return [backup] if backup is not None else []
    return [EdgeTTSProvider()]


def get_tts_provider() -> TTSProvider:
    """Factory function returning the configured TTS provider (Edge if the choice is not usable)."""
    global _google
    provider_name = settings.TTS_PROVIDER.lower().strip()
    if provider_name == "openai":
        return OpenAITTSProvider()
    if provider_name == "edge" and edge_down() and google_backup() is not None:
        return google_backup()  # Edge failed recently: use Google until the pause is over
    if provider_name == "google":
        try:
            _google = _google or GoogleTTSProvider()
            return _google
        except ValueError as exc:
            import logging

            logging.getLogger("ai_voice_agent.tts").warning("%s; using Edge voices", exc)
    return EdgeTTSProvider()


# Fixed phrases (greeting, waiting line...) are synthesised once and reused:
# zero TTS cost and zero latency after the first time.
_phrase_cache: dict[tuple[str, str], bytes] = {}


async def synthesize_cached(tts: TTSProvider, text: str, voice: str | None = None) -> bytes:
    key = (voice or settings.voice_for_text(text), text)
    if key not in _phrase_cache:
        _phrase_cache[key] = await tts.synthesize(text, voice=voice)
    return _phrase_cache[key]
