"""
Per-call cost estimate in INR. Target: under Rs 1 per call minute.
Rates are list prices checked 2026-10-04; update them when providers change prices.
"""

from dataclasses import dataclass

from backend.config import settings

# USD rates
STT_USD_PER_HOUR = 0.04  # Groq whisper-large-v3-turbo
LLM_USD_PER_M_INPUT = 0.075  # Groq openai/gpt-oss-20b (llama-3.1-8b retired 2026-08-16)
LLM_USD_PER_M_OUTPUT = 0.30
TTS_USD_PER_M_CHARS = 4.0  # Google WaveNet (first 4M chars/month free)
# INR rates
TELEPHONY_INR_PER_MIN = 0.50  # Exotel, approximate
MESSAGE_INR = 0.0  # WhatsApp service reply inside 24 h window (template: ~0.11-0.16)


@dataclass
class CallUsage:
    call_seconds: float = 0.0
    stt_seconds: float = 0.0
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    tts_chars: int = 0
    tts_free_tier: bool = True
    messages: int = 0
    telephony: bool = True  # False for browser test calls


def call_cost_inr(u: CallUsage, usd_to_inr: float | None = None) -> dict:
    fx = usd_to_inr or settings.USD_TO_INR
    parts = {
        "telephony": u.call_seconds / 60 * TELEPHONY_INR_PER_MIN if u.telephony else 0.0,
        "stt": u.stt_seconds / 3600 * STT_USD_PER_HOUR * fx,
        "llm": (u.llm_input_tokens * LLM_USD_PER_M_INPUT
                + u.llm_output_tokens * LLM_USD_PER_M_OUTPUT) / 1e6 * fx,
        "tts": 0.0 if u.tts_free_tier else u.tts_chars / 1e6 * TTS_USD_PER_M_CHARS * fx,
        "messages": u.messages * MESSAGE_INR,
    }
    total = sum(parts.values())
    minutes = u.call_seconds / 60 if u.call_seconds else 0
    return {
        **{k: round(v, 3) for k, v in parts.items()},
        "total_inr": round(total, 2),
        "inr_per_min": round(total / minutes, 2) if minutes else 0.0,
        "over_budget": bool(minutes) and total / minutes > settings.COST_ALERT_INR_PER_MIN,
    }
