"""
One live voice conversation.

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

from backend.accounts.profile import Profile
from backend.config import DEVANAGARI_END, DEVANAGARI_START, settings
from backend.db.recorder import CallRecorder
from backend.db.recorder import recorder as default_recorder
from backend.metrics.cost import CallUsage, call_cost_inr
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
from backend.pipeline.understanding import extract_email, extract_name, normalize_phone
from backend.pipeline.vad import VADSegmenter
from backend.services.llm import LLMProvider, get_llm_provider
from backend.services.stt import STTProvider, get_stt_provider
from backend.services.tts import (
    EdgeTTSProvider,
    TTSProvider,
    backup_providers,
    get_tts_provider,
    mark_failed,
    synthesize_cached,
)
from backend.tools import contacts as contacts_mod
from backend.tools import scheduling as sch
from backend.tools.calendar import calendar_for
from backend.tools.gmail import format_results, gmail_for
from backend.services.conversation import record_conversation_event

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
        recorder: CallRecorder | None = None,
        calendar=None,
        gmail=None,
        source: str = "browser",
        caller_number: str | None = None,
        transfer=None,
        profile: Profile | None = None,
    ):
        self.send = send
        self.recorder = recorder or default_recorder
        # the call's owner: their names, numbers, rules and tools (default: you, from .env)
        self.profile = profile or Profile.from_settings(self.recorder.user_id)
        self.stt = stt or get_stt_provider()
        self.llm = llm or get_llm_provider()
        self.tts = tts or get_tts_provider()
        self.segmenter = VADSegmenter(vad)
        self.phone_sim = settings.PHONE_SIM if phone_sim is None else phone_sim
        self.hub = hub or relay_hub
        has_number = self.profile.is_default or bool(self.profile.owner_whatsapp)
        self.business = None
        
        # Business mode: always use BusinessAgent, which handles RAG first and WhatsApp fallback on abstention
        # Ignore the frontend 'relay' parameter in business mode
        if self.profile.business_mode:
            from backend.business.agent import BusinessAgent
            self.business = BusinessAgent(self)
            wants_relay = False
        else:
            # Personal mode: respect the frontend relay parameter
            wants_relay = self.profile.relay_enabled if relay is None else relay
        
        self.relay = bool(wants_relay and has_number and self.hub.available())
        self.owner_to = None if self.profile.is_default else self.profile.owner_whatsapp

        self.call_id = uuid.uuid4().hex[:4]  # short code shown to the owner
        self.db_id = str(uuid.uuid4())  # primary key in the database
        self.calendar = calendar if calendar is not None else calendar_for(self.profile)
        self.gmail = gmail if gmail is not None else gmail_for(self.profile)
        self.caller_number = normalize_phone(caller_number)
        self.contact: dict | None = None
        self.caller_name: str | None = None
        self.transfer_fn = transfer  # async (number) -> bool, provided by phone transports that can transfer
        self.max_task: asyncio.Task | None = None
        self.source = source
        self.started = time.monotonic()
        self.outcome: str | None = None
        self.owner_replies = 0
        self.barge_ins = 0
        self.usage = CallUsage(telephony=source != "browser")
        self.state = "SCREENING" if self.relay else "ASSISTANT"
        self.language = self.profile.default_language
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
        self._rec("call_started", call_id=self.db_id, code=self.call_id, source=self.source,
                  caller_number=self.caller_number)
        self.max_task = asyncio.create_task(self._max_duration())
        if self.profile.tool("contacts"):
            self.contact = await contacts_mod.lookup(self.caller_number, user_id=self._uid)
        if self.contact:
            self.caller_name = self.contact["name"]
        if self.contact and self.contact["is_blocked"]:
            self.outcome = "blocked"
            if self.relay:
                self._owner(f"🚫 Blocked number {self.caller_number} called; I ended the call.")
            self._run(self._finish(prompts.blocked_line(profile=self.profile), "blocked", notify=False), "end")
            return
        if self.contact and self.contact["is_vip"]:
            if self.relay:
                hint = " Reply /transfer to take it." if self.transfer_fn else ""
                self._owner(f"⭐ VIP {self.caller_name} ({self.caller_number}) is calling (#{self.call_id}).{hint}")
            if self.profile.vip_auto_transfer and self.transfer_fn:
                self._run(self._transfer(), "transfer")
                return
            self._run(self._speak_fixed(prompts.vip_greeting(self.caller_name, profile=self.profile)), "greeting")
            return
        if self.business is not None:
            self._run(self._speak_fixed(self.business.greeting()), "greeting")
            return
        self._run(self._speak_fixed(prompts.greeting(profile=self.profile)), "greeting")

    @property
    def _uid(self) -> str | None:
        """Owner id for per-user lookups (None = the .env owner's default)."""
        return None if self.profile.is_default else self.profile.user_id

    def _rec(self, kind: str, **data) -> None:
        self.recorder.record(kind, user_id=self.profile.user_id, **data)

    def _owner(self, text: str) -> None:
        """Message to this call's owner, fire-and-forget."""
        self.hub.send_owner_later(text, to=self.owner_to)

    async def _owner_now(self, text: str) -> bool:
        return await self.hub.send_owner(text, to=self.owner_to)

    @property
    def caller_label(self) -> str:
        if self.caller_name and self.caller_number:
            return f" from {self.caller_name} ({self.caller_number})"
        if self.caller_name or self.caller_number:
            return f" from {self.caller_name or self.caller_number}"
        return ""

    async def _max_duration(self) -> None:
        await asyncio.sleep(self.profile.max_call_s)
        if not self.ended:
            if self.relay:
                self._owner(self.hub.message_taken_text(self, "time"))
            await self._finish(prompts.time_up_line(self.language, profile=self.profile), "max_duration", notify=False)

    async def close(self) -> None:
        self._cancel_timeout()
        if self.max_task and not self.max_task.done():
            self.max_task.cancel()
        await self._cancel_response()
        if self.relay:
            self.hub.unregister(self)
            if not self.ended:
                self.ended = True
                message = f"Call #{self.call_id} ended: the caller hung up ({self.turns} turns)."
                self._owner(message)
                self._record_relay("out", message)
        self._record_end()
        if self.business is not None:
            self.business.after_call()
        logger.info("Session %s closed after %d turns; latency %s", self.call_id, self.turns, self.timer.summary())

    def _record_end(self) -> None:
        self.usage.call_seconds = time.monotonic() - self.started
        if self.outcome is None:
            if not self.relay:
                self.outcome = "answered"
            else:
                self.outcome = "relayed" if self.owner_replies else "hung_up"
        cost = call_cost_inr(self.usage)
        purpose = (self.caller_lines[0] if self.caller_lines else next(
            (m["content"] for m in self.history if m["role"] == "user"), None))
        self._rec(
            "call_ended", call_id=self.db_id, outcome=self.outcome, language=self.language,
            purpose=purpose[:500] if purpose else None, stages=self.timer.summary(),
            barge_ins=self.barge_ins, usage={**self.usage.__dict__, "browser": self.source == "browser"}, cost=cost,
        )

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
            self.barge_ins += 1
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
            await self._speak_fixed(prompts.repeat_line(self.language, profile=self.profile), remember=False)
            return
        if is_probably_noise(text, seconds):
            await self.send({"type": "ignored", "text": text})
            return

        self.turns += 1
        self.usage.stt_seconds += len(audio) / SAMPLE_RATE
        self._rec("turn", call_id=self.db_id, speaker="caller", text=text)
        self.language = _language_of(text)
        self.history.append({"role": "user", "content": text})
        await self.send({"type": "transcript", "role": "user", "text": text})
        
        # Record conversation event for caller transcript
        await record_conversation_event(
            call_id=self.call_id,
            user_id=self.profile.user_id,
            event_type="transcript",
            speaker="caller",
            message=text,
            source="stt",
            delivery_status="delivered",
        )

        # Always try RAG first for knowledge questions (unless it's an action-oriented query)
        # Check if this looks like an action (booking, transfer, message, etc.)
        action_keywords = {
            "book", "booking", "appointment", "schedule", "reserve", "slot", "time",
            "transfer", "handoff", "person", "human", "staff", "operator", "representative",
            "message", "take a message", "leave a message", "call me back", "callback",
            "end", "goodbye", "bye", "hang up",
        }
        text_lower = text.lower()
        looks_like_action = any(kw in text_lower for kw in action_keywords)

        # Try RAG first if KB is available and not an action
        rag_used = False
        rag_abstained = False
        rag_result = None
        rag_confidence = 0.0
        
        if self.profile.tool("faq") and not looks_like_action:
            try:
                from backend.business import kb
                from backend.services.rag.generation import generate_grounded_answer
                
                # For default profile, use "demo-user" to access KB documents uploaded via dashboard
                kb_user_id = self._uid if self._uid else "demo-user"
                
                rag_result = await generate_grounded_answer(
                    user_id=kb_user_id,
                    query=text,
                    strategy="hybrid_rrf",
                    top_k=6,
                )
                
                if not rag_result.get("abstention_reason") and rag_result.get("answer"):
                    # RAG provided a confident answer - speak it directly
                    rag_answer_text = rag_result["answer"]
                    citations = rag_result.get("citations", [])
                    doc_name = citations[0].get("document_filename") if citations else None
                    await self.send({
                        "type": "rag_status",
                        "used": True,
                        "count": rag_result.get("retrieved_chunks_count", len(citations)),
                        "confidence": rag_result.get("confidence", 1.0),
                        "document": doc_name,
                        "strategy": rag_result.get("retrieval_strategy", "hybrid_rrf"),
                    })
                    await self._speak_fixed(rag_answer_text, remember=True)
                    logger.info(
                        "RAG answer (personal): confidence=%.2f, chunks=%d, strategy=%s",
                        rag_result["confidence"],
                        rag_result["retrieved_chunks_count"],
                        rag_result["retrieval_strategy"],
                    )
                    rag_used = True
                    return
                else:
                    # RAG abstained - will fall through to relay or LLM
                    rag_abstained = True
                    rag_confidence = rag_result.get("confidence", 0.0)
                    logger.info(
                        "RAG abstained (personal): reason=%s, confidence=%.2f",
                        rag_result.get("abstention_reason"),
                        rag_confidence,
                    )
            except Exception as exc:
                logger.exception("RAG answer generation failed in personal mode")

        # Business mode takes priority if available
        if self.business is not None:
            await self.business.handle_turn(text, metrics, turn_end)
            return

        # If we have relay enabled and RAG didn't provide an answer, use relay
        if self.relay:
            # If RAG was tried and abstained, send a brief message before relaying
            if rag_abstained and rag_result:
                await self._speak_fixed(
                    prompts.repeat_line(self.language, profile=self.profile),
                    remember=False,
                )
                # Notify owner of unanswered question via WhatsApp relay
                self.hub.send_owner_later(
                    f"🙋 Call #{self.call_id}{self.caller_label} - RAG couldn't answer: "
                    f"'{text}' (reason: {rag_result.get('abstention_reason', 'unknown')}, confidence={rag_confidence:.2f})",
                    to=self.owner_to,
                )
            await self._relay_caller_turn(text, metrics, turn_end)
            return

        # No relay: use RAG context with LLM (personal mode without relay)
        rag_context = ""
        if not rag_used:
            try:
                from backend.business import kb
                kb_user_id = self._uid if self._uid else "demo-user"
                results = await kb.hybrid_search(user_id=kb_user_id, query=text, k=4)
                
                relevant = [r for r in results if r.get("score", 0) > 0.005]
                if relevant:
                    chunks_text = "\n".join([f"- ({r.get('document_filename', 'doc')}): {r.get('text', '')}" for r in relevant[:3]])
                    rag_context = f"\n\nContext from Knowledge Base documents:\n{chunks_text}\nUse this verified information to answer the user accurately and concisely."
                    await self.send({
                        "type": "rag_status",
                        "used": True,
                        "count": len(relevant),
                        "document": relevant[0].get("document_filename"),
                        "strategy": "hybrid_rrf",
                    })
                else:
                    await self.send({"type": "rag_status", "used": False, "count": 0})
            except Exception as e:
                logger.warning("RAG retrieval failed in session: %s", e)
                await self.send({"type": "rag_status", "used": False, "count": 0})

        await self._speak_llm(self._messages(extra_system=rag_context), metrics, turn_end)

    # ---------------- relay mode ----------------
    async def _relay_caller_turn(self, text: str, metrics: dict, turn_end: float) -> None:
        first = self.state == "SCREENING"
        self.caller_lines.append(text)
        if first and not self.caller_name:
            self.caller_name = extract_name(text)
            if self.caller_name:
                self._rec("caller_name", call_id=self.db_id, name=self.caller_name)
        message = self.hub.caller_turn_text(self, text, first)
        self._owner(message)
        self._record_relay("out", message)
        if self.calendar is not None and (sch.find_day(text) or sch.find_time(text)):
            self._background(self._send_free_slots(text))
        if first:
            self._background(self._first_turn_checks(text))
        await self.send({"type": "relay_sent", "text": text})
        self.state = "WAITING_OWNER"
        self._restart_timeout()
        line = prompts.waiting_line(self.language, profile=self.profile) if first else prompts.ack_line(self.language, profile=self.profile)
        metrics["first_audio_ms"] = _ms(turn_end)
        await self.send({"type": "metrics", **metrics})
        await self._speak_fixed(line)
        await self.send({"type": "waiting_owner", "timeout_s": self.profile.relay_timeout_s})

    def on_owner_message(self, text: str) -> None:
        """Called by the relay hub (from the webhook); never blocks."""
        logger.info("[SESSION %s] on_owner_message: text=%s, state=%s, ended=%s", self.call_id, text[:100], self.state, self.ended)
        if self.ended:
            logger.warning("[SESSION %s] on_owner_message: call already ended, ignoring", self.call_id)
            return
        task = asyncio.create_task(self._deliver_owner_message(text))
        self.hub._tasks.add(task)
        task.add_done_callback(self.hub._tasks.discard)

    async def _deliver_owner_message(self, text: str) -> None:
        logger.info("[SESSION %s] _deliver_owner_message: text=%s, state=%s", self.call_id, text[:100], self.state)
        command = text.strip().lower()
        if command.startswith("/"):
            self._record_relay("in", text)
        if command == "/end":
            await self._finish(prompts.goodbye_line(self.language, profile=self.profile), "owner_end")
            return
        if command == "/msg":
            await self._take_message("owner")
            return
        if command.startswith("/book"):
            await self._book(text.strip()[5:])
            return
        if command == "/transfer":
            await self._transfer()
            return
        if command in ("/help", "/?"):
            self._owner(HELP)
            return

        self._cancel_timeout()
        self.owner_replies += 1
        self._record_relay("in", text)
        self._rec("turn", call_id=self.db_id, speaker="owner", text=text)
        await self.send({"type": "owner_message", "text": text})
        
        # Record conversation event for owner message
        await record_conversation_event(
            call_id=self.call_id,
            user_id=self.profile.user_id,
            event_type="owner_message",
            speaker="owner",
            message=text,
            source="whatsapp",
            delivery_status="received",
        )
        
        if self._busy():  # let the current line (e.g. transcribing a new turn) finish first
            with contextlib.suppress(Exception):
                await asyncio.wait_for(asyncio.shield(self.response_task), timeout=10)
        self.state = "SPEAKING_REPLY"
        logger.info("[SESSION %s] Starting _speak_owner_reply, state=%s", self.call_id, self.state)
        self._run(self._speak_owner_reply(text), "owner_reply")

    async def _speak_owner_reply(self, text: str) -> None:
        """Pass the owner's typed message to the caller: rephrased naturally, or word for word as a fallback."""
        logger.info("[SESSION %s] _speak_owner_reply: text=%s, rephrase=%s", self.call_id, text[:100], self.profile.rephrase)
        line = None
        if self.profile.rephrase:
            messages = [{"role": "system", "content": prompts.owner_reply_prompt(self.language, profile=self.profile)},
                        {"role": "user", "content": prompts.owner_reply_user_message(text, profile=self.profile)}]
            try:
                self.usage.llm_input_tokens += sum(len(m["content"]) for m in messages) // 4
                out = await asyncio.wait_for(self.llm.generate(messages), timeout=min(settings.LLM_TIMEOUT_SECS, 8))
                self.usage.llm_output_tokens += len(out) // 4
                out = clean_for_tts(out.strip().strip('"').removeprefix("Say:").strip())
                if prompts.looks_like_relay(text, out):
                    line = out
                else:
                    logger.warning("Rephrased owner reply rejected (model answered instead of relaying): %r", out[:120])
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Rephrasing the owner's reply failed (%s); saying it word for word", exc)
        final_text = line or prompts.relay_verbatim(text, self.language, profile=self.profile)
        logger.info("[SESSION %s] Speaking owner reply: %s", self.call_id, final_text[:100])
        await self._speak_tts(final_text, remember=True, source="relay")
        await self.send({"type": "agent_done"})
        self.state = "WAITING_CALLER"

    # ---------------- calendar ----------------
    def _background(self, coro) -> None:
        task = asyncio.create_task(coro)
        self.hub._tasks.add(task)
        task.add_done_callback(self.hub._tasks.discard)

    async def _first_turn_checks(self, text: str) -> None:
        """Context for the owner only: recent emails about the caller, and a spam warning. Never spoken."""
        if self.gmail is not None:
            terms = [t for t in [self.caller_name, (self.caller_number or "")[-10:]] if t]
            if terms:
                try:
                    found = await self.gmail.search(terms, days=settings.EMAIL_CONTEXT_DAYS)
                    if found:
                        message = f"📧 #{self.call_id} recent emails about {' / '.join(terms)}:\n{format_results(found)}"
                        await self._owner_now(message)
                        self._record_relay("out", message)
                except Exception as exc:
                    logger.warning("Gmail search failed: %s", exc)
        if self.profile.spam_check and self.profile.tool("spam_check") and not (self.contact and self.contact["is_vip"]):
            try:
                verdict = await self.llm.generate([{"role": "system", "content": prompts.SPAM_CHECK_PROMPT},
                                                   {"role": "user", "content": text}])
            except Exception:
                return
            if verdict.strip().upper().startswith("SPAM"):
                number = f" /block {self.caller_number}" if self.caller_number else ""
                message = f"⚠️ #{self.call_id} looks like a sales/spam call. Reply /end to end it.{(' Or' + number) if number else ''}"
                await self._owner_now(message)
                self._record_relay("out", message)

    async def _transfer(self) -> None:
        target = self.profile.owner_phone
        if self.transfer_fn is None or not target or not self.profile.tool("transfer"):
            self._owner("Transfer works on real phone calls once a phone number is connected (and your phone number is set).")
            return
        self._cancel_timeout()
        await self._speak_fixed(prompts.transfer_line(self.language, profile=self.profile))
        try:
            ok = await self.transfer_fn(target)
        except Exception as exc:
            logger.exception("Transfer failed")
            ok = False
            self._owner(f"Transfer failed: {exc}")
        if ok:
            self.outcome = "transferred"
            self.ended = True
            self.state = "ENDED"
            self._owner(f"📲 #{self.call_id} transferred to your phone.")
        else:
            self._owner("Transfer is not supported on this phone line; carry on by WhatsApp.")

    async def _send_free_slots(self, caller_text: str) -> None:
        from backend.pipeline.relay import free_text

        day = sch.find_day(caller_text) or sch.now().date()
        reply = await free_text(day.isoformat(), self.calendar, profile=self.profile)
        message = f"#{self.call_id} {reply}\nTo book: /book {day.strftime('%d/%m')} 4pm"
        await self._owner_now(message)
        self._record_relay("out", message)

    async def _book(self, arg: str) -> None:
        """Owner command /book <day> <time> [minutes]: check rules + calendar, create the event, tell the caller."""
        owner = self._owner
        if self.calendar is None:
            owner("Calendar not connected: connect Google Calendar in the dashboard (or set GOOGLE_CALENDAR_ID in .env).")
            return
        attendee_email = extract_email(arg)
        if attendee_email:
            arg = arg.replace(attendee_email, " ")
        try:
            start, minutes = sch.parse_booking(arg, default_minutes=self.profile.meeting_minutes)
        except ValueError as exc:
            owner(f"❌ {exc}. Example: /book kal 4pm  or  /book 12/10 16:30 45")
            return
        end = start + sch.timedelta(minutes=minutes)
        problem = sch.booking_problem(start, end, profile=self.profile)
        if problem:
            owner(f"❌ {problem}. Nothing booked.")
            return
        try:
            if await self.calendar.busy(start, end):  # re-check right before booking
                day_start, day_end = (sch.datetime.combine(start.date(), t, sch.tz()) for t in sch.working_hours(self.profile))
                slots = sch.free_slots(start.date(), await self.calendar.busy(day_start, day_end), minutes, profile=self.profile)
                owner(f"❌ You're busy at {sch.fmt_time(start)}. Free {sch.fmt_day(start.date())}: {sch.fmt_slots(slots)}")
                return
            purpose = self.caller_lines[0] if self.caller_lines else ""
            who = self.caller_name or f"caller #{self.call_id}"
            event = await self.calendar.create_event(
                start, end, summary=f"Call with {who}",
                description=f"Booked by your voice agent during call #{self.call_id}.\nCaller said: {purpose}")
        except Exception as exc:
            logger.exception("Booking failed")
            owner(f"❌ Calendar error, nothing booked: {exc}")
            return
        self._rec("booking", call_id=self.db_id, start=start, end=end,
                             event_id=event.get("id"), attendee=who)
        if attendee_email and self.gmail is not None:
            self._background(self._send_confirmation(attendee_email, start, end))
        owner(f"✅ Booked {sch.fmt_day(start.date())}, {sch.fmt_time(start)}-{sch.fmt_time(end)}. Telling the caller now.")
        self._cancel_timeout()
        self.owner_replies += 1
        self.outcome = "booked"
        self.state = "SPEAKING_REPLY"
        owner_name = self.profile.owner_name
        self._run(self._speak_owner_reply(
            f"Your meeting with {owner_name} is booked for {sch.spoken_when(start)}."), "owner_reply")

    async def _send_confirmation(self, to: str, start, end) -> None:
        owner = self.profile.owner_name
        body = (f"Hello,\n\nYour meeting with {owner} is confirmed for {sch.spoken_when(start)} "
                f"(until {sch.fmt_time(end)}, India time).\n\nThis email was sent by {owner}'s assistant.")
        try:
            await self.gmail.send(to, f"Meeting with {owner}: {sch.fmt_day(start.date())}, {sch.fmt_time(start)}", body)
            self._owner(f"✉️ Confirmation emailed to {to}.")
        except Exception as exc:
            self._owner(f"Could not email {to}: {exc}")

    def _restart_timeout(self) -> None:
        self._cancel_timeout()
        self.timeout_task = asyncio.create_task(self._timeout_after(self.profile.relay_timeout_s))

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
        message = self.hub.message_taken_text(self, reason)
        self._owner(message)
        self._record_relay("out", message)
        self._rec("message_taken", call_id=self.db_id, message=" / ".join(self.caller_lines) or "(nothing)")
        await self._finish(prompts.take_message_line(self.language, profile=self.profile), reason, notify=False)

    async def _finish(self, line: str, reason: str, notify: bool = True) -> None:
        self._cancel_timeout()
        if self._busy() and self.response_task is not asyncio.current_task():
            await self._cancel_response()
        await self._speak_fixed(line)
        self.ended = True
        self.state = "ENDED"
        if self.outcome != "booked":
            self.outcome = {"timeout": "message", "owner": "message", "owner_end": "relayed"}.get(reason, reason)
        await self.send({"type": "call_ended", "reason": reason})
        if notify and self.relay:
            message = f"Call #{self.call_id} ended ({self.turns} turns)."
            self._owner(message)
            self._record_relay("out", message)

    # ---------------- speaking ----------------
    async def _speak_llm(self, messages, metrics: dict, turn_end: float, quiet: bool = False) -> list[str]:
        """Stream the LLM, speak each sentence as soon as it is complete. Returns what was sent."""
        spoken: list[str] = []
        try:
            splitter = SentenceSplitter()
            t_llm = time.perf_counter()
            self.usage.llm_input_tokens += sum(len(m["content"]) for m in messages) // 4  # rough estimate
            async for delta in self.llm.stream(messages):
                self.usage.llm_output_tokens += max(1, len(delta) // 4)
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
                await self._speak_fixed(prompts.repeat_line(self.language, profile=self.profile), remember=False)
        finally:
            if spoken:  # only what was actually sent to the caller stays in history
                self.history.append({"role": "assistant", "content": " ".join(spoken)})
        return spoken

    async def _say(self, sentence: str, spoken: list[str], metrics: dict, turn_end: float, quiet: bool) -> None:
        sentence = clean_for_tts(sentence)
        if not sentence:
            return
        t = time.perf_counter()
        audio = await self._synth(sentence)
        self.usage.tts_chars += len(sentence)
        self.timer.record("tts", _ms(t))
        if not spoken and not quiet:
            metrics["tts_first_ms"] = _ms(t)
            metrics["first_audio_ms"] = _ms(turn_end)  # caller stopped -> first audio ready
            self.timer.record("first_audio", metrics["first_audio_ms"])
            await self.send({"type": "metrics", **metrics})
        await self._send_audio(sentence, audio)
        spoken.append(sentence)

    async def _speak_tts(self, text: str, remember: bool = True, source: str = "llm") -> None:
        text = clean_for_tts(text)
        if not text:
            return
        self.usage.tts_chars += len(text)
        await self._send_audio(text, await self._synth(text))
        if remember:
            self.history.append({"role": "assistant", "content": text})
        
        # Record conversation event for TTS output
        await record_conversation_event(
            call_id=self.call_id,
            user_id=self.profile.user_id,
            event_type="agent_response",
            speaker="agent",
            message=text,
            source=source,
            delivery_status="delivered",
        )

    def _backup_voices(self) -> list[TTSProvider]:
        if isinstance(self.tts, EdgeTTSProvider):
            return backup_providers(self.tts)
        return [EdgeTTSProvider()]

    async def _voice(self, make) -> bytes:
        """Run make(provider) with the main voice, then the backups (never dead air).
        A backup that works is kept for the rest of the call."""
        try:
            return await make(self.tts)
        except Exception as exc:
            last = exc
        for backup in self._backup_voices():
            try:
                audio = await make(backup)
            except Exception as exc:
                last = exc
                continue
            logger.warning("Voice %s failed (%s); using %s for this call", type(self.tts).__name__,
                           str(last).splitlines()[0][:120], type(backup).__name__)
            mark_failed(self.tts)
            self.tts = backup
            return audio
        mark_failed(self.tts)
        raise last

    async def _synth(self, text: str) -> bytes:
        return await self._voice(lambda tts: tts.synthesize(text))

    async def _speak_fixed(self, text: str, remember: bool = True, source: str = "llm") -> None:
        try:
            audio = await self._voice(lambda tts: synthesize_cached(tts, text))
        except Exception as exc:
            # no voice works at all: show the text and say why, instead of hanging
            logger.error("No voice available: %s", str(exc).splitlines()[0][:200])
            await self.send({"type": "agent_text", "text": text})
            await self.send({"type": "error", "message": "Voice unavailable (Edge was rejected and no backup voice "
                             "is set up). Enable Google Text-to-Speech or try again later."})
            if remember:
                self.history.append({"role": "assistant", "content": text})
            return
        await self._send_audio(text, audio)
        if remember:
            self.history.append({"role": "assistant", "content": text})
        
        # Record conversation event for agent response
        await record_conversation_event(
            call_id=self.call_id,
            user_id=self.profile.user_id,
            event_type="agent_response",
            speaker="agent",
            message=text,
            source=source,
            delivery_status="delivered",
        )

    def _record_relay(self, direction: str, body: str) -> None:
        if direction == "out":
            self.usage.messages += 1
        channel = ",".join(c.name for c in self.hub.channels) or "none"
        self._rec("relay", call_id=self.db_id, direction=direction, channel=channel, body=body)

    async def _send_audio(self, text: str, audio: bytes) -> None:
        self._rec("turn", call_id=self.db_id, speaker="agent", text=text)
        self.agent_speaking = True
        await self.send({"type": "agent_text", "text": text})
        await self.send({"type": "audio", "format": "mp3", "data": base64.b64encode(audio).decode()})

    def _messages(self, extra_system: str = "") -> list[dict[str, str]]:
        recent = self.history[-settings.MAX_HISTORY_TURNS * 2 :]
        system_content = prompts.get_system_prompt(self.profile)
        if extra_system:
            system_content += "\n" + extra_system
        return [{"role": "system", "content": system_content}] + recent

