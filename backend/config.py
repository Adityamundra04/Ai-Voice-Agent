import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic_settings import BaseSettings


# ============================================================
# Load .env from project root
# ============================================================

# This file is expected to be somewhere inside:
# ai-voice-agent/backend/...
#
# parents[1] points to:
# ai-voice-agent/

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, override=True)


# ============================================================
# Application Settings
# ============================================================

class Settings(BaseSettings):

    # --------------------------------------------------------
    # Groq API
    # --------------------------------------------------------

    GROQ_API_KEY: str = os.getenv(
        "GROQ_API_KEY",
        ""
    )

    # --------------------------------------------------------
    # LLM Settings
    # --------------------------------------------------------

    LLM_API_KEY: str = os.getenv(
        "LLM_API_KEY",
        ""
    ) or os.getenv(
        "GROQ_API_KEY",
        ""
    )

    LLM_BASE_URL: str = os.getenv(
        "LLM_BASE_URL",
        "https://api.groq.com/openai/v1"
    )

    # Current Groq-supported model
    LLM_MODEL: str = os.getenv(
        "LLM_MODEL",
        "openai/gpt-oss-20b"
    )

    # --------------------------------------------------------
    # System Prompt
    # --------------------------------------------------------

    SYSTEM_PROMPT: str = os.getenv(
        "SYSTEM_PROMPT",
        (
            "You are a helpful, concise AI voice assistant. "
            "Speak naturally and keep responses suitable for "
            "voice conversation. "
            "Keep responses brief, usually 1 to 3 sentences, "
            "unless the user asks for more details."
        )
    )

    # Number of previous conversation turns to remember
    MAX_HISTORY_TURNS: int = int(
        os.getenv(
            "MAX_HISTORY_TURNS",
            "10"
        )
    )

    # --------------------------------------------------------
    # TTS Settings
    # --------------------------------------------------------

    TTS_PROVIDER: str = os.getenv(
        "TTS_PROVIDER",
        "edge"
    )

    TTS_API_KEY: str = os.getenv(
        "TTS_API_KEY",
        ""
    )

    TTS_VOICE: str = os.getenv(
        "TTS_VOICE",
        "en-US-EmmaNeural"
    )

    # --------------------------------------------------------
    # RAG Settings
    # --------------------------------------------------------

    RAG_ENABLED: bool = os.getenv("RAG_ENABLED", "true").lower() == "true"
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "4"))
    RAG_CHUNK_SIZE: int = int(os.getenv("RAG_CHUNK_SIZE", "800"))
    RAG_CHUNK_OVERLAP: int = int(os.getenv("RAG_CHUNK_OVERLAP", "100"))
    RAG_EMBEDDING_MODEL: str = os.getenv(
        "RAG_EMBEDDING_MODEL",
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    # --------------------------------------------------------
    # Audio Limits
    # --------------------------------------------------------

    MAX_AUDIO_SIZE_BYTES: int = int(
        os.getenv(
            "MAX_AUDIO_SIZE_BYTES",
            str(25 * 1024 * 1024)
        )
    )

    # --------------------------------------------------------
    # URLs
    # --------------------------------------------------------

    FRONTEND_URL: str = os.getenv(
        "FRONTEND_URL",
        "http://localhost:5173"
    )

    BACKEND_URL: str = os.getenv(
        "BACKEND_URL",
        "http://localhost:8000"
    )

    # --------------------------------------------------------
    # CORS
    # --------------------------------------------------------

    @property
    def cors_origins(self) -> List[str]:

        origins = [
            self.FRONTEND_URL.rstrip("/"),
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]

        # Remove duplicates while preserving order
        return list(dict.fromkeys(origins))


# ============================================================
# Global settings instance
# ============================================================

settings = Settings()