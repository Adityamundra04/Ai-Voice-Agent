"""Fake providers and audio for pipeline tests (no network, no keys)."""

import asyncio

import numpy as np

from backend.pipeline.audio import float_to_pcm16
from backend.services.llm import LLMProvider
from backend.services.stt import STTProvider
from backend.services.tts import TTSProvider

SR = 16000


def tone(seconds: float, amp: float = 0.3) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    return (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(SR * seconds), dtype=np.float32)


def chunks(audio: np.ndarray, size: int = 512):
    for i in range(0, len(audio), size):
        yield float_to_pcm16(audio[i : i + size])


class FakeSTT(STTProvider):
    def __init__(self, text: str = "नमस्ते, मैं रवि बोल रहा हूँ।"):
        self.text, self.calls = text, 0

    async def transcribe(self, audio_bytes: bytes, filename: str = "audio.wav") -> str:
        assert audio_bytes[:4] == b"RIFF", "STT must receive a WAV file"
        self.calls += 1
        return self.text


class FakeLLM(LLMProvider):
    def __init__(self, parts: list[str], delay: float = 0.0):
        self.parts, self.delay, self.seen = parts, delay, []

    async def generate(self, messages):
        return "".join(self.parts)

    async def stream(self, messages):
        self.seen.append(messages)
        for part in self.parts:
            await asyncio.sleep(self.delay)
            yield part


class FakeTTS(TTSProvider):
    async def synthesize(self, text: str, voice: str | None = None) -> bytes:
        return b"MP3:" + text.encode()
