"""
Application settings.

Every value comes from the .env file in the project root (see .env.example
for the full list with comments). Defaults below are safe for development.
"""

from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"

# Also export .env into os.environ, for modules that read os.getenv directly
# (backend/rag/*). Real environment variables win over the file.
load_dotenv(ENV_FILE, override=False)

DEVANAGARI_START, DEVANAGARI_END = "ऀ", "ॿ"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
        env_ignore_empty=True,
    )

    # ---------------- App ----------------
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    BACKEND_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    PUBLIC_BASE_URL: str = ""
    SECRET_KEY: str = ""
    ENCRYPTION_KEY: str = ""

    # ---------------- Owner ----------------
    OWNER_NAME: str = "the owner"
    OWNER_PHONE: str = ""
    OWNER_WHATSAPP: str = ""
    OWNER_TIMEZONE: str = "Asia/Kolkata"
    AGENT_NAME: str = "Riya"
    DEFAULT_LANGUAGE: str = "hi"  # hi | en

    # ---------------- STT + LLM (Groq) ----------------
    GROQ_API_KEY: str = ""
    STT_PROVIDER: str = "groq"
    STT_MODEL: str = "whisper-large-v3-turbo"
    STT_LANGUAGE: str = ""  # "" = auto-detect, or "hi" / "en"
    LLM_API_KEY: str = ""  # empty = reuse GROQ_API_KEY
    LLM_BASE_URL: str = "https://api.groq.com/openai/v1"
    LLM_MODEL: str = "openai/gpt-oss-20b"
    LLM_TEMPERATURE: float = 0.4
    LLM_MAX_TOKENS: int = 400  # gpt-oss counts its (short) reasoning in this budget
    LLM_REASONING_EFFORT: str = "low"  # gpt-oss: low = fastest first word
    LLM_TIMEOUT_SECS: float = 15.0
    MAX_HISTORY_TURNS: int = 6
    SYSTEM_PROMPT: str = ""  # empty = use backend/pipeline/prompts.py

    # ---------------- TTS ----------------
    TTS_PROVIDER: str = "edge"  # edge | google | openai
    TTS_VOICE: str = ""  # optional: force one voice for everything
    TTS_VOICE_HI: str = "hi-IN-SwaraNeural"
    TTS_VOICE_EN: str = "en-IN-NeerjaNeural"
    GOOGLE_TTS_CREDENTIALS: str = ""
    GOOGLE_TTS_VOICE_HI: str = "hi-IN-Wavenet-A"
    GOOGLE_TTS_VOICE_EN: str = "en-IN-Wavenet-A"
    TTS_API_KEY: str = ""

    # ---------------- Voice activity detection (streaming) ----------------
    VAD_MODEL_PATH: str = "backend/pipeline/models/silero_vad.onnx"
    VAD_THRESHOLD: float = 0.5
    VAD_START_SECS: float = 0.2  # speech this long = caller started talking (barge-in)
    VAD_STOP_SECS: float = 0.6  # silence this long = caller finished
    VAD_MIN_UTTERANCE_SECS: float = 0.3
    VAD_MAX_UTTERANCE_SECS: float = 15.0
    PHONE_SIM: bool = False  # make browser audio sound like an 8 kHz phone line

    # ---------------- Telephony ----------------
    TELEPHONY_PROVIDER: str = "exotel"
    EXOTEL_ACCOUNT_SID: str = ""
    EXOTEL_API_KEY: str = ""
    EXOTEL_API_TOKEN: str = ""
    EXOTEL_SUBDOMAIN: str = "api.in.exotel.com"
    EXOTEL_PHONE_NUMBER: str = ""
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""
    TWILIO_WHATSAPP_FROM: str = "whatsapp:+14155238886"  # Twilio WhatsApp Sandbox number

    # ---------------- Live relay ----------------
    RELAY_CHANNEL: str = "telegram"  # comma list: telegram, twilio_whatsapp, whatsapp, sms
    RELAY_TIMEOUT_SECS: float = 30  # no reply from you in this time -> agent takes a message
    RELAY_ENABLED: bool = True  # relay caller turns to you (needs a configured channel)
    RELAY_REPHRASE: bool = True  # LLM turns your typed reply into a natural spoken sentence
    SMS_FALLBACK_ENABLED: bool = True
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_OWNER_CHAT_ID: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_BUSINESS_ACCOUNT_ID: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""

    # ---------------- Google OAuth (Calendar + Gmail) ----------------
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/oauth/google/callback"
    GOOGLE_SCOPES: str = (
        "https://www.googleapis.com/auth/calendar.readonly "
        "https://www.googleapis.com/auth/calendar.events "
        "https://www.googleapis.com/auth/gmail.readonly "
        "https://www.googleapis.com/auth/gmail.send"
    )

    # ---------------- Database ----------------
    DATABASE_URL: str = "postgresql+asyncpg://voice:voice@localhost:5432/voice_agent"

    # ---------------- Limits, cost, privacy ----------------
    MAX_CALL_SECS: int = 300
    MAX_AUDIO_SIZE_BYTES: int = 25 * 1024 * 1024
    COST_ALERT_INR_PER_MIN: float = 1.0
    USD_TO_INR: float = 88.0
    RECORDING_ENABLED: bool = False
    TRANSCRIPT_RETENTION_DAYS: int = 180

    # ---------------- RAG (Phase 3) ----------------
    RAG_ENABLED: bool = False
    RAG_TOP_K: int = 4
    RAG_CHUNK_SIZE: int = 800
    RAG_CHUNK_OVERLAP: int = 100
    RAG_EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # ---------------- Helpers ----------------
    @property
    def llm_api_key(self) -> str:
        return self.LLM_API_KEY or self.GROQ_API_KEY

    @property
    def google_scopes(self) -> list[str]:
        return self.GOOGLE_SCOPES.split()

    @property
    def cors_origins(self) -> list[str]:
        origins = [
            self.FRONTEND_URL.rstrip("/"),
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
        return list(dict.fromkeys(origins))

    def voice_for(self, language: str) -> str:
        """TTS voice for a language code ('hi' or 'en')."""
        if self.TTS_VOICE:
            return self.TTS_VOICE
        google = self.TTS_PROVIDER.lower() == "google"
        if language.lower().startswith("hi"):
            return self.GOOGLE_TTS_VOICE_HI if google else self.TTS_VOICE_HI
        return self.GOOGLE_TTS_VOICE_EN if google else self.TTS_VOICE_EN

    def voice_for_text(self, text: str) -> str:
        """Hindi voice if the text has Devanagari script, else the default language."""
        if any(DEVANAGARI_START <= ch <= DEVANAGARI_END for ch in text):
            return self.voice_for("hi")
        return self.voice_for(self.DEFAULT_LANGUAGE)

    def missing_for_startup(self) -> list[str]:
        """Settings needed right now (Week 0-1) that are still empty."""
        needed = {"GROQ_API_KEY": self.GROQ_API_KEY, "SECRET_KEY": self.SECRET_KEY}
        return [name for name, value in needed.items() if not value]


settings = Settings()
