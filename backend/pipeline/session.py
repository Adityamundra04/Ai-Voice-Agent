"""
One live voice conversation (SRS CONV-1..8, RELAY-1..11, NFR-1..5).

Audio in (16 kHz PCM16 frames) -> VAD -> on end of turn -> STT (whole utterance), then:
  relay mode (a relay channel is configured):
      caller's words go to the owner (WhatsApp); agent says a short waiting line;
      the owner's typed reply is turned into a spoken sentence and played to the caller;
      no reply within RELAY_TIMEOUT_SECS -> the agent takes a message and ends the call.
  assistant mode (no relay): the LLM answers the caller directly, streamed sentence by sentence.
If the caller starts speaking while the agent is talking or thinking, the reply is cancelled
at once (barge-in) and only the sentences already sent stay in history.

The session talks to its transport (browser WebSocket now, phone later) only through
`send`, an async function taking a JSON-able dict.
"""

import asyncio
import base64
import contextlib
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

import numpy as np

from backend.config import DEVANAGARI_END, DEVANAGARI_START, settings
from backend.metrics.timing import StageTimer
from backend.pipeline import prompts
from backend.pipeline.audio import (
    SAMPLE_RATE,
    float_to_pcm16,
    pcm16_to_float,
    pcm16_to_wav,
    simulate_phone_line,
)
from backend.pipeline.relay import HELP, RelayHub, relay_hub
from backend.pipeline.text import SentenceSplitter, clean_for_tts, is_probably_noise
from backend.pipeline.vad import VADSegmenter
from backend.services.llm import LLMProvider, get_llm_provider
from backend.services.stt import STTProvider, get_stt_provider
from backend.services.tts import TTSProvider, get_tts_provider, synthesize_cached

logger = logging.getLogger("ai_voice_agent.session")

Send = Callable[[dict], Awaitable[None]]


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 1)


def _language_of(text: str) -> str:
    return "hi" if any(DEVANAGARI_START <= ch <= DEVANAGARI_END for ch in text) else "en"


class VoiceSession:
    def __init__(
        self,
        send: Send,
        stt: STTProvider | None = None,
        llm: LLMProvider | None = None,
        tts: TTSProvider | None = None,
        vad=None,
        phone_sim: bool | None = None,
        relay: bool | None = None,
        hub: RelayHub | None = None,
    ):
        self.send = send
        self.stt = stt or get_stt_provider()
        self.llm = llm or get_llm_provider()
        self.tts = tts or get_tts_provider()
        self.segmenter = VADSegmenter(vad)
        self.phone_sim = settings.PHONE_SIM if phone_sim is None else phone_sim
        self.hub = hub or relay_hub
        wants_relay = settings.RELAY_ENABLED if relay is None else relay
        self.relay = bool(wants_relay and self.hub.available())

        self.call_id = uuid.uuid4().hex[:4]
        self.state = "SCREENING" if self.relay else "ASSISTANT"
        self.language = settings.DEFAULT_LANGUAGE
        self.history: list[dict[str, str]] = []
        self.caller_lines: list[str] = []
        self.timer = StageTimer()
        self.response_task: asyncio.Task | None = None
        self.response_kind: str | None = None
        self.timeout_task: asyncio.Task | None = None
        self.agent_speaking = False  # audio sent and the client has not finished playing it
        self.ended = False
        self.turns = 0

    # ---------------- lifecycle ----------------
    async def start(self) -> None:
        await self.send({"type": "ready", "vad": self.segmenter.vad.name, "phone_sim": self.phone_sim,
                         "relay": self.relay, "call_id": self.call_id})
        if self.relay:
            self.hub.register(self)
        self._run(self._speak_fixed(prompts.greeting()), "greeting")

    async def close(self) -> None:
        self._cancel_timeout()
        await self._cancel_response()
        if self.relay:
            self.hub.unregister(self)
            if not self.ended:
                self.ended = True
                self.hub.send_owner_later(f"Call #{self.call_id} ended: the caller hung up ({self.turns} turns).")
        logger.info("Session %s closed after %d turns; latency %s", self.call_id, self.turns, self.timer.summary())

    # ---------------- input from the caller ----------------
    async def on_audio(self, pcm: bytes) -> None:
        if self.ended:
            return
        audio = pcm16_to_float(pcm)
        if self.phone_sim:
            audio = simulate_phone_line(audio)
        for event in self.segmenter.push(audio):
            if event.kind == "start":
                await self._on_speech_start()
            else:
                self._run(self._handle_turn(event.audio, time.perf_counter()), "turn")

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
        """Barge-in: stop the current speech now."""
        was_active = self.agent_speaking or self._busy()
        await self._cancel_response()
        self.agent_speaking = False
        if was_active:
            await self.send({"type": "interrupt"})

    def _run(self, coro, kind: str) -> None:
        if self._busy():  # normally already cancelled by barge-in
            self.response_task.cancel()
        self.response_task = asyncio.create_task(coro)
        self.response_kind = kind

    async def _cancel_response(self) -> None:
        task, self.response_task = self.response_task, None
        if task and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    # ---------------- one caller turn ----------------
    async def _handle_turn(self, audio: np.ndarray, turn_end: float) -> None:
        # speech length, without the trailing silence that ended the turn
        seconds = max(0.0, len(audio) / SAMPLE_RATE - settings.VAD_STOP_SECS)
        if seconds < settings.VAD_MIN_UTTERANCE_SECS:
            return
        await self.send({"type": "thinking"})
        metrics: dict[str, float] = {"utterance_s": round(seconds, 2)}
        try:
            t = time.perf_counter()
            text = (await self.stt.transcribe(pcm16_to_wav(float_to_pcm16(audio)), "turn.wav")).strip()
            metrics["stt_ms"] = _ms(t)
            self.timer.record("stt", metrics["stt_ms"])
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("STT failed")
            await self.send({"type": "error", "message": f"Speech recognition failed: {exc}"})
            await self._speak_fixed(prompts.repeat_line(self.language), remember=False)
            return
        if is_probably_noise(text, seconds):
            await self.send({"type": "ignored", "text": text})
            return

        self.turns += 1
        self.language = _language_of(text)
        self.history.append({"role": "user", "content": text})
        await self.send({"type": "transcript", "role": "user", "text": text})

        if self.relay:
            await self._relay_caller_turn(text, metrics, turn_end)
        else:
            await self._speak_llm(self._messages(), metrics, turn_end)

    # ---------------- relay mode ----------------
    async def _relay_caller_turn(self, text: str, metrics: dict, turn_end: float) -> None:
        first = self.state == "SCREENING"
        self.caller_lines.append(text)
        self.hub.send_owner_later(self.hub.caller_turn_text(self, text, first))
        await self.send({"type": "relay_sent", "text": text})
        self.state = "WAITING_OWNER"
        self._restart_timeout()
        line = prompts.waiting_line(self.language) if first else prompts.ack_line(self.language)
        metrics["first_audio_ms"] = _ms(turn_end)
        await self.send({"type": "metrics", **metrics})
        await self._speak_fixed(line)
        await self.send({"type": "waiting_owner", "timeout_s": settings.RELAY_TIMEOUT_SECS})

    def on_owner_message(self, text: str) -> None:
        """Called by the relay hub (from the webhook); never blocks."""
        if self.ended:
            return
        task = asyncio.create_task(self._deliver_owner_message(text))
        self.hub._tasks.add(task)
        task.add_done_callback(self.hub._tasks.discard)

    async def _deliver_owner_message(self, text: str) -> None:
        command = text.strip().lower()
        if command == "/end":
            await self._finish(prompts.goodbye_line(self.language), "owner_end")
            return
        if command == "/msg":
            await self._take_message("owner")
            return
        if command == "/transfer":
            self.hub.send_owner_later("Transfer needs a real phone number; it will work once the phone line is connected.")
            return
        if command in ("/help", "/?"):
            self.hub.send_owner_later(HELP)
            return

        self._cancel_timeout()
        await self.send({"type": "owner_message", "text": text})
        if self._busy():  # let the current line (e.g. transcribing a new turn) finish first
            with contextlib.suppress(Exception):
                await asyncio.wait_for(asyncio.shield(self.response_task), timeout=10)
        self.state = "SPEAKING_REPLY"
        self._run(self._speak_owner_reply(text), "owner_reply")

    async def _speak_owner_reply(self, text: str) -> None:
        spoken: list[str] = []
        if settings.RELAY_REPHRASE:
            messages = [{"role": "system", "content": prompts.owner_reply_prompt(self.language)},
                        {"role": "user", "content": text}]
            spoken = await self._speak_llm(messages, {}, time.perf_counter(), quiet=True)
        if not spoken:  # rephrasing off or failed: say the owner's words as they are
            await self._speak_tts(text, remember=True)
        self.state = "WAITING_CALLER"

    def _restart_timeout(self) -> None:
        self._cancel_timeout()
        self.timeout_task = asyncio.create_task(self._timeout_after(settings.RELAY_TIMEOUT_SECS))

    def _cancel_timeout(self) -> None:
        if self.timeout_task and not self.timeout_task.done():
            self.timeout_task.cancel()
        self.timeout_task = None

    async def _timeout_after(self, seconds: float) -> None:
        await asyncio.sleep(seconds)
        if self.state == "WAITING_OWNER" and not self.ended:
            self.timeout_task = None
            await self._take_message("timeout")

    async def _take_message(self, reason: str) -> None:
        self.state = "TAKING_MESSAGE"
        self.hub.send_owner_later(self.hub.message_taken_text(self, reason))
        await self._finish(prompts.take_message_line(self.language), reason, notify=False)

    async def _finish(self, line: str, reason: str, notify: bool = True) -> None:
        self._cancel_timeout()
        if self._busy() and self.response_task is not asyncio.current_task():
            await self._cancel_response()
        await self._speak_fixed(line)
        self.ended = True
        self.state = "ENDED"
        await self.send({"type": "call_ended", "reason": reason})
        if notify and self.relay:
            self.hub.send_owner_later(f"Call #{self.call_id} ended ({self.turns} turns).")

    # ---------------- speaking ----------------
    async def _speak_llm(self, messages, metrics: dict, turn_end: float, quiet: bool = False) -> list[str]:
        """Stream the LLM, speak each sentence as soon as it is complete. Returns what was sent."""
        spoken: list[str] = []
        try:
            splitter = SentenceSplitter()
            t_llm = time.perf_counter()
            async for delta in self.llm.stream(messages):
                if "llm_ttft_ms" not in metrics:
                    metrics["llm_ttft_ms"] = _ms(t_llm)
                    self.timer.record("llm_ttft", metrics["llm_ttft_ms"])
                for sentence in splitter.push(delta):
                    await self._say(sentence, spoken, metrics, turn_end, quiet)
            for sentence in splitter.flush():
                await self._say(sentence, spoken, metrics, turn_end, quiet)
            await self.send({"type": "agent_done"})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("LLM/TTS failed")
            await self.send({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
            if not spoken and not quiet:
                await self._speak_fixed(prompts.repeat_line(self.language), remember=False)
        finally:
            if spoken:  # only what was actually sent to the caller stays in history
                self.history.append({"role": "assistant", "content": " ".join(spoken)})
        return spoken

    async def _say(self, sentence: str, spoken: list[str], metrics: dict, turn_end: float, quiet: bool) -> None:
        sentence = clean_for_tts(sentence)
        if not sentence:
            return
        t = time.perf_counter()
        audio = await self.tts.synthesize(sentence)
        self.timer.record("tts", _ms(t))
        if not spoken and not quiet:
            metrics["tts_first_ms"] = _ms(t)
            metrics["first_audio_ms"] = _ms(turn_end)  # caller stopped -> first audio ready
            self.timer.record("first_audio", metrics["first_audio_ms"])
            await self.send({"type": "metrics", **metrics})
        await self._send_audio(sentence, audio)
        spoken.append(sentence)

    async def _speak_tts(self, text: str, remember: bool = True) -> None:
        text = clean_for_tts(text)
        if not text:
            return
        await self._send_audio(text, await self.tts.synthesize(text))
        if remember:
            self.history.append({"role": "assistant", "content": text})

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

