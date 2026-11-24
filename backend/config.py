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

# Also export .env into os.environ (real environment variables win over the file).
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
    FRONTEND_URL: str = "http://localhost:5173"
    PUBLIC_BASE_URL: str = ""
    SECRET_KEY: str = ""
    DASHBOARD_PASSWORD: str = ""  # set on a public server; the dashboard asks for it
    ENCRYPTION_KEY: str = ""

    # ---------------- Owner ----------------
    OWNER_NAME: str = "the owner"
    OWNER_PHONE: str = ""
    OWNER_WHATSAPP: str = ""
    OWNER_TIMEZONE: str = "Asia/Kolkata"
    AGENT_NAME: str = "Riya"
    OWNER_EMAIL: str = ""  # your login email for the dashboard (default: GMAIL_ADDRESS)
    DEFAULT_LANGUAGE: str = "hi"  # hi | en

    # ---------------- STT + LLM (Groq) ----------------
    GROQ_API_KEY: str = ""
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

    # ---------------- Telephony + WhatsApp (Twilio) ----------------
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""
    TWILIO_WHATSAPP_FROM: str = "whatsapp:+14155238886"  # Twilio WhatsApp Sandbox number
    TWILIO_SMS_FROM: str = ""  # number that sends missed-call follow-up SMS (business mode)

    # ---------------- Live relay ----------------
    RELAY_CHANNEL: str = "twilio_whatsapp"
    RELAY_TIMEOUT_SECS: float = 120  # no reply from you in this time -> agent takes a message
    RELAY_ENABLED: bool = True  # relay caller turns to you (needs a configured channel)
    RELAY_REPHRASE: bool = True  # turn your typed reply into a natural spoken sentence
    SPAM_CHECK: bool = True  # warn the owner when the first words sound like sales/spam
    VIP_AUTO_TRANSFER: bool = False  # phone calls only: put VIPs straight through

    # ---------------- Google Calendar (service account, no OAuth) ----------------
    GOOGLE_SERVICE_ACCOUNT_FILE: str = ""  # path to the JSON key, e.g. service-account.json
    GOOGLE_CALENDAR_ID: str = ""  # your Gmail address for your main calendar
    WORKING_HOURS: str = "10:00-19:00"
    WORKING_DAYS: str = "mon,tue,wed,thu,fri,sat"
    MEETING_MINUTES: int = 30

    # ---------------- Gmail (App Password, no Google Cloud needed) ----------------
    GMAIL_ADDRESS: str = ""
    GMAIL_APP_PASSWORD: str = ""
    EMAIL_CONTEXT_DAYS: int = 30  # how far back to look for emails mentioning the caller

    # ---------------- Accounts ----------------
    ALLOW_SIGNUP: bool = False  # true = anyone can create an account with email OTP (pilots)
    AUTH_TOKEN_DAYS: int = 30  # how long a dashboard login lasts
    OTP_EMAIL_FROM: str = ""  # Gmail that sends login codes (default: GMAIL_ADDRESS + GMAIL_APP_PASSWORD)
    CALLER_RATE_LIMIT: int = 5  # max calls from one number per 10 minutes, per account

    # ---------------- Business mode: FAQ knowledge base ----------------
    KB_MAX_UPLOAD_MB: int = 10
    KB_TOP_K: int = 4  # FAQ passages given to the agent per question
    KB_CHUNK_SIZE: int = 800
    KB_CHUNK_OVERLAP: int = 100

    # ---------------- Database ----------------
    DATABASE_URL: str = "postgresql+asyncpg://voice:voice@127.0.0.1:5433/voice_agent"

    # ---------------- Limits, cost, privacy ----------------
    MAX_CALL_SECS: int = 300
    COST_ALERT_INR_PER_MIN: float = 1.0
    USD_TO_INR: float = 88.0
    TRANSCRIPT_RETENTION_DAYS: int = 180

    # ---------------- Helpers ----------------
    @property
    def llm_api_key(self) -> str:
        return self.LLM_API_KEY or self.GROQ_API_KEY

    @property
    def cors_origins(self) -> list[str]:
        origins = [
            self.FRONTEND_URL.rstrip("/"),
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            "http://localhost:5175",
            "http://127.0.0.1:5175",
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
        """Settings the app cannot start without."""
        needed = {"GROQ_API_KEY": self.GROQ_API_KEY, "SECRET_KEY": self.SECRET_KEY}
        return [name for name, value in needed.items() if not value]


settings = Settings()
