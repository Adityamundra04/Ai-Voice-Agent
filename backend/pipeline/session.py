"""
One live voice conversation (SRS CONV-1..8, NFR-1..3).

Audio in (16 kHz PCM16 frames) -> VAD -> on end of turn:
    STT (whole utterance) -> LLM (streamed) -> sentence by sentence -> TTS -> audio out
If the caller starts speaking while the agent is talking or thinking, the reply is
cancelled at once (barge-in) and only the sentences already sent stay in history.

The session talks to its transport (browser WebSocket now, phone later) only
through `send`, an async function taking a JSON-able dict.
"""

import asyncio
import base64
import contextlib
import logging
import time
from collections.abc import Awaitable, Callable

import numpy as np

from backend.config import settings
from backend.metrics.timing import StageTimer
from backend.pipeline import prompts
from backend.pipeline.audio import (
    SAMPLE_RATE,
    float_to_pcm16,
    pcm16_to_float,
    pcm16_to_wav,
    simulate_phone_line,
)
from backend.pipeline.text import SentenceSplitter, clean_for_tts, is_probably_noise
from backend.pipeline.vad import VADSegmenter
from backend.services.llm import LLMProvider, get_llm_provider
from backend.services.stt import STTProvider, get_stt_provider
from backend.services.tts import TTSProvider, get_tts_provider, synthesize_cached

logger = logging.getLogger("ai_voice_agent.session")

Send = Callable[[dict], Awaitable[None]]


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 1)


class VoiceSession:
    def __init__(
        self,
        send: Send,
        stt: STTProvider | None = None,
        llm: LLMProvider | None = None,
        tts: TTSProvider | None = None,
        vad=None,
        phone_sim: bool | None = None,
    ):
        self.send = send
        self.stt = stt or get_stt_provider()
        self.llm = llm or get_llm_provider()
        self.tts = tts or get_tts_provider()
        self.segmenter = VADSegmenter(vad)
        self.phone_sim = settings.PHONE_SIM if phone_sim is None else phone_sim
        self.history: list[dict[str, str]] = []
        self.timer = StageTimer()
        self.response_task: asyncio.Task | None = None
        self.agent_speaking = False  # audio sent and the client has not finished playing it
        self.turns = 0

    # ---------------- lifecycle ----------------
    async def start(self) -> None:
        await self.send({"type": "ready", "vad": self.segmenter.vad.name, "phone_sim": self.phone_sim})
        self.response_task = asyncio.create_task(self._speak_fixed(prompts.greeting()))

    async def close(self) -> None:
        await self._cancel_response()
        logger.info("Session closed after %d turns; latency %s", self.turns, self.timer.summary())

    # ---------------- input ----------------
    async def on_audio(self, pcm: bytes) -> None:
        audio = pcm16_to_float(pcm)
        if self.phone_sim:
            audio = simulate_phone_line(audio)
        for event in self.segmenter.push(audio):
            if event.kind == "start":
                await self._on_speech_start()
            else:
                self._start_response(event.audio, time.perf_counter())

    async def on_control(self, message: dict) -> None:
        kind = message.get("type")
        if kind == "playback_done":
            self.agent_speaking = False
        elif kind == "interrupt":
            await self.interrupt()

    async def _on_speech_start(self) -> None:
        if self.agent_speaking or self._busy():
            await self.interrupt()
        await self.send({"type": "user_speaking"})

    def _busy(self) -> bool:
        return self.response_task is not None and not self.response_task.done()

    async def interrupt(self) -> None:
        """Barge-in: stop the current reply now."""
        was_active = self.agent_speaking or self._busy()
        await self._cancel_response()
        self.agent_speaking = False
        if was_active:
            await self.send({"type": "interrupt"})

    async def _cancel_response(self) -> None:
        task, self.response_task = self.response_task, None
        if task and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    def _start_response(self, audio: np.ndarray, turn_end: float) -> None:
        if self._busy():  # should not happen: speech start already interrupted it
            self.response_task.cancel()
        self.response_task = asyncio.create_task(self._respond(audio, turn_end))

    # ---------------- one turn ----------------
    async def _respond(self, audio: np.ndarray, turn_end: float) -> None:
        # speech length, without the trailing silence that ended the turn
        seconds = max(0.0, len(audio) / SAMPLE_RATE - settings.VAD_STOP_SECS)
        if seconds < settings.VAD_MIN_UTTERANCE_SECS:
            return
        await self.send({"type": "thinking"})
        metrics: dict[str, float] = {"utterance_s": round(seconds, 2)}
        spoken: list[str] = []
        try:
            t = time.perf_counter()
            text = (await self.stt.transcribe(pcm16_to_wav(float_to_pcm16(audio)), "turn.wav")).strip()
            metrics["stt_ms"] = _ms(t)
            self.timer.record("stt", metrics["stt_ms"])
            if is_probably_noise(text, seconds):
                await self.send({"type": "ignored", "text": text})
                return
            self.turns += 1
            self.history.append({"role": "user", "content": text})
            await self.send({"type": "transcript", "role": "user", "text": text})

            splitter = SentenceSplitter()
            t_llm = time.perf_counter()
            async for delta in self.llm.stream(self._messages()):
                if "llm_ttft_ms" not in metrics:
                    metrics["llm_ttft_ms"] = _ms(t_llm)
                    self.timer.record("llm_ttft", metrics["llm_ttft_ms"])
                for sentence in splitter.push(delta):
                    await self._say(sentence, spoken, metrics, turn_end)
            for sentence in splitter.flush():
                await self._say(sentence, spoken, metrics, turn_end)
            await self.send({"type": "agent_done"})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Turn failed")
            await self.send({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
            if not spoken:
                await self._speak_fixed(prompts.repeat_line(), remember=False)
        finally:
            if spoken:  # only what the caller actually heard (or was sent) stays in history
                self.history.append({"role": "assistant", "content": " ".join(spoken)})

    async def _say(self, sentence: str, spoken: list[str], metrics: dict, turn_end: float) -> None:
        sentence = clean_for_tts(sentence)
        if not sentence:
            return
        t = time.perf_counter()
        audio = await self.tts.synthesize(sentence)
        self.timer.record("tts", _ms(t))
        if not spoken:
            metrics["tts_first_ms"] = _ms(t)
            metrics["first_audio_ms"] = _ms(turn_end)  # caller stopped -> first audio ready
            self.timer.record("first_audio", metrics["first_audio_ms"])
            await self.send({"type": "metrics", **metrics})
        await self._send_audio(sentence, audio)
        spoken.append(sentence)

    async def _speak_fixed(self, text: str, remember: bool = True) -> None:
        audio = await synthesize_cached(self.tts, text)
        await self._send_audio(text, audio)
        if remember:
            self.history.append({"role": "assistant", "content": text})

    async def _send_audio(self, text: str, audio: bytes) -> None:
        self.agent_speaking = True
        await self.send({"type": "agent_text", "text": text})
        await self.send({"type": "audio", "format": "mp3", "data": base64.b64encode(audio).decode()})

    def _messages(self) -> list[dict[str, str]]:
        recent = self.history[-settings.MAX_HISTORY_TURNS * 2 :]
        return [{"role": "system", "content": prompts.get_system_prompt()}] + recent
