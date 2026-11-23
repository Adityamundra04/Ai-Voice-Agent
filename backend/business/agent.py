"""
Business mode conversation. The agent answers the caller itself, from the business's
facts and FAQ documents, and can act through tools that are validated in code:
  check_slots, book (appointments table), handoff (transfer to staff or WhatsApp the staff),
  take_message, end_call.
The LLM asks for a tool by replying with one line `ACTION {json}` (works with any streaming model);
everything else it says is spoken, sentence by sentence, exactly like personal mode.
"""

import asyncio
import json
import logging
import re
import time
from datetime import date

from backend.business import kb, slots
from backend.business.prompts import build_business_prompt, business_greeting, followup_text
from backend.business.rag_tool import rag_answer
from backend.pipeline import prompts
from backend.pipeline.text import SentenceSplitter
from backend.pipeline.understanding import normalize_phone
from backend.tools import scheduling as sch

logger = logging.getLogger("ai_voice_agent.business")

MAX_TOOL_STEPS = 3
ACTION = "ACTION"


def parse_action(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start: end + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("tool") else None


class BusinessAgent:
    def __init__(self, session):
        self.s = session
        self.profile = session.profile
        self.biz = self.profile.business or {}

    @property
    def kb_user_id(self) -> str:
        """
        Get the user_id to use for Knowledge Base queries.
        Falls back to 'demo-user' for the default owner profile to match
        the KB dashboard's behavior when not authenticated.
        """
        if self.profile.is_default:
            return "demo-user"
        return self.profile.user_id

    # ---------------- greeting and turns ----------------
    def greeting(self) -> str:
        return business_greeting(self.profile, self.s.language)

    @property
    def booking_on(self) -> bool:
        return bool(self.biz.get("booking_enabled", True)) and self.profile.tool("booking")

    # Keywords that suggest the caller wants an action (booking, transfer, message)
    ACTION_KEYWORDS = {
        "book", "booking", "appointment", "schedule", "reserve", "slot", "time",
        "transfer", "handoff", "person", "human", "staff", "operator", "representative",
        "message", "take a message", "leave a message", "call me back", "callback",
        "end", "goodbye", "bye", "hang up",
    }

    def _looks_like_action(self, text: str) -> bool:
        """Check if the query looks like it needs an action (tool use) rather than just information."""
        text_lower = text.lower()
        return any(kw in text_lower for kw in self.ACTION_KEYWORDS)

    async def handle_turn(self, text: str, metrics: dict, turn_end: float) -> None:
        """
        Handle a caller turn using RAG for knowledge questions,
        falling back to tool-calling for actions.
        """
        # Track if we used RAG for this turn
        used_rag = False
        rag_answer_text = None
        
        # Try RAG first for knowledge questions (not action-oriented)
        if self.biz.get("faq_enabled", True) and self.profile.tool("faq"):
            if not self._looks_like_action(text):
                t = time.perf_counter()
                try:
                    rag_result = await rag_answer(
                        user_id=self.kb_user_id,
                        query=text,
                        default_language=self.s.language,
                        strategy="hybrid_rrf",
                        top_k=6,
                    )
                    metrics["rag_ms"] = round((time.perf_counter() - t) * 1000, 1)
                    
                    if not rag_result["should_abstain"] and rag_result["answer"]:
                        # RAG provided a confident answer - speak it directly
                        rag_answer_text = rag_result["answer"]
                        used_rag = True
                        citations = rag_result.get("citations", [])
                        doc_name = citations[0].get("document_filename") if citations else None
                        await self.s.send({
                            "type": "rag_status",
                            "used": True,
                            "count": rag_result.get("retrieved_chunks_count", len(citations)),
                            "confidence": rag_result.get("confidence", 1.0),
                            "document": doc_name,
                            "strategy": rag_result.get("retrieval_strategy", "hybrid_rrf"),
                        })
                        await self.s._speak_fixed(rag_answer_text, remember=True)
                        # Log RAG usage for debugging
                        logger.info(
                            "RAG answer: confidence=%.2f, chunks=%d, strategy=%s",
                            rag_result["confidence"],
                            rag_result["retrieved_chunks_count"],
                            rag_result["retrieval_strategy"],
                        )
                        return
                    else:
                        # RAG abstained - respond directly instead of falling through to tool-calling
                        # which could trigger WhatsApp relay via LLM tool-use
                        await self.s.send({"type": "rag_status", "used": False, "count": 0})
                        # RAG abstained - log reason and respond directly to caller
                        abstention_reason = rag_result.get("abstention_reason")
                        rag_confidence = rag_result.get("confidence", 0.0)
                        logger.info(
                            "RAG abstained: reason=%s, confidence=%.2f",
                            abstention_reason,
                            rag_confidence,
                        )
                        
                        # Respond directly to caller - do not fall through to LLM tool-calling
                        # which could trigger WhatsApp relay unnecessarily
                        await self.s._speak_fixed(
                            prompts.repeat_line(self.s.language, profile=self.profile),
                            remember=False,
                        )
                        # Notify owner of unanswered question via WhatsApp relay
                        await self._notify(
                            f"🙋 Call #{self.s.call_id}{self.s.caller_label} - RAG couldn't answer: "
                            f"'{text}' (reason: {abstention_reason}, confidence={rag_confidence:.2f})"
                        )
                        return
                except Exception as exc:
                    logger.exception("RAG answer generation failed, falling back to tool-calling")
                    metrics["rag_ms"] = round((time.perf_counter() - t) * 1000, 1)
        
        # Fallback: Use existing tool-calling flow for actions or when RAG abstains
        # Get FAQ chunks for context (legacy BM25 search for backward compatibility)
        faq: list[str] = []
        if self.biz.get("faq_enabled", True) and self.profile.tool("faq") and not used_rag:
            t = time.perf_counter()
            try:
                faq = await kb.search(self.kb_user_id, text)
            except Exception:
                logger.exception("FAQ search failed")
            metrics["rag_ms"] = round((time.perf_counter() - t) * 1000, 1)
        
        system = build_business_prompt(self.profile, faq, self.booking_on)
        for step in range(MAX_TOOL_STEPS + 1):
            recent = self.s.history[-12:]
            kind, out = await self._stream([{"role": "system", "content": system}, *recent], metrics, turn_end, step)
            if kind != "action":
                return
            if step == MAX_TOOL_STEPS:
                break
            result = await self.run_tool(out)
            if result is None:  # the tool ended or transferred the call
                return
            self.s.history.append({"role": "assistant", "content": out})
            self.s.history.append({"role": "user", "content": f"TOOL RESULT (not said by the caller): {result}"})
        await self.s._speak_fixed(prompts.repeat_line(self.s.language, profile=self.profile), remember=False)

    async def _stream(self, messages: list[dict], metrics: dict, turn_end: float, step: int) -> tuple[str, object]:
        """Speak the reply as it streams, unless it is an ACTION line. Returns ("speak", sentences) or ("action", text)."""
        s = self.s
        spoken: list[str] = []
        splitter = SentenceSplitter()
        head, mode = "", None  # mode: None (undecided) | "speak" | "action"
        quiet = step > 0  # first-audio latency is measured on the first answer only
        try:
            t_llm = time.perf_counter()
            s.usage.llm_input_tokens += sum(len(m["content"]) for m in messages) // 4
            async for delta in s.llm.stream(messages):
                s.usage.llm_output_tokens += max(1, len(delta) // 4)
                if "llm_ttft_ms" not in metrics:
                    metrics["llm_ttft_ms"] = round((time.perf_counter() - t_llm) * 1000, 1)
                    s.timer.record("llm_ttft", metrics["llm_ttft_ms"])
                if mode == "action":
                    head += delta
                    continue
                if mode is None:
                    head += delta
                    stripped = head.lstrip()
                    if stripped.startswith(ACTION):
                        mode = "action"
                        continue
                    if len(stripped) < len(ACTION) and ACTION.startswith(stripped):
                        continue  # might still become ACTION
                    mode, delta, head = "speak", head, ""
                for sentence in splitter.push(delta):
                    if ACTION in sentence:  # the model talked first, then asked for a tool
                        before, _, after = sentence.partition(ACTION)
                        if before.strip():
                            await s._say(before, spoken, metrics, turn_end, quiet)
                        mode, head = "action", ACTION + after
                        break
                    await s._say(sentence, spoken, metrics, turn_end, quiet)
            if mode is None and head.strip() and not head.lstrip().startswith(ACTION):
                mode = "speak"
                for sentence in splitter.push(head):
                    await s._say(sentence, spoken, metrics, turn_end, quiet)
            if mode == "action" or head.lstrip().startswith(ACTION):
                rest = "".join(splitter.flush())
                return "action", (head + rest).strip()
            for sentence in splitter.flush():
                if ACTION in sentence:
                    before, _, after = sentence.partition(ACTION)
                    if before.strip():
                        await s._say(before, spoken, metrics, turn_end, quiet)
                    return "action", ACTION + after
                await s._say(sentence, spoken, metrics, turn_end, quiet)
            await s.send({"type": "agent_done"})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Business reply failed")
            await s.send({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
            if not spoken:
                await s._speak_fixed(prompts.repeat_line(s.language, profile=self.profile), remember=False)
        finally:
            if spoken:
                s.history.append({"role": "assistant", "content": " ".join(spoken)})
        return "speak", spoken

    # ---------------- tools ----------------
    async def run_tool(self, action_text: str) -> str | None:
        action = parse_action(action_text)
        if action is None:
            return "ERROR: the ACTION line was not valid JSON. Answer the caller directly instead."
        tool = str(action.get("tool"))
        await self.s.send({"type": "tool", "tool": tool, "args": {k: v for k, v in action.items() if k != "tool"}})
        try:
            if tool == "check_slots":
                return await self.check_slots(action)
            if tool == "book":
                return await self.book(action)
            if tool == "handoff":
                return await self.handoff(str(action.get("reason") or "caller asked for a person"))
            if tool == "take_message":
                return await self.take_message(str(action.get("message") or ""))
            if tool == "end_call":
                await self.s._finish(prompts.goodbye_line(self.s.language, profile=self.profile), "completed", notify=False)
                return None
        except Exception as exc:
            logger.exception("Tool %s failed", tool)
            return f"ERROR: {tool} failed ({exc}). Apologise and offer to take a message."
        return f"ERROR: unknown tool {tool}."

    def _day(self, text) -> date | None:
        if not text:
            return None
        text = str(text)
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return sch.find_day(text)

    def _service(self, name) -> slots.Service | None:
        if not slots.services(self.biz):
            return slots.Service("Appointment", self.profile.meeting_minutes)
        return slots.find_service(self.biz, name)

    async def check_slots(self, action: dict) -> str:
        if not self.booking_on:
            return "Bookings are not taken by phone. Offer to take a message."
        day = self._day(action.get("day")) or sch.now().date()
        service = self._service(action.get("service"))
        if service is None:
            names = ", ".join(x.name for x in slots.services(self.biz))
            return f"Which service? Options: {names}. Ask the caller."
        uid = self.profile.user_id
        for offset in range(0, 7):  # this day, else the next day with space
            d = date.fromordinal(day.toordinal() + offset)
            starts = slots.free_starts(self.biz, d, service.minutes, await slots.booked_on(uid, d), profile=self.profile)
            if starts:
                prefix = "" if offset == 0 else f"Nothing free on {sch.fmt_day(day)}. "
                return f"{prefix}Free for {service.name} on {sch.fmt_day(d)}: {slots.fmt_starts(starts)}."
        return f"No free times for {service.name} in the next 7 days. Offer to take a message."

    async def book(self, action: dict) -> str:
        if not self.booking_on:
            return "Bookings are not taken by phone. Offer to take a message."
        day, at = self._day(action.get("day")), sch.find_time(str(action.get("time") or ""))
        if day is None or at is None:
            return "FAILED: I need both a day and a time. Ask the caller."
        service = self._service(action.get("service"))
        if service is None:
            return f"FAILED: which service? Options: {', '.join(x.name for x in slots.services(self.biz))}."
        name = str(action.get("name") or self.s.caller_name or "").strip()
        if not name:
            return "FAILED: ask the caller's name first."
        phone = normalize_phone(str(action.get("phone") or "")) or self.s.caller_number
        start = sch.datetime.combine(day, at, sch.tz())
        try:
            appt = await slots.book(self.profile.user_id, self.biz, start, service, name, phone,
                                    call_id=self.s.db_id, profile=self.profile)
        except slots.BookingError as exc:
            free = await self.check_slots({"day": day.isoformat(), "service": service.name})
            return f"FAILED: {exc}. {free}"
        self.s.outcome = "booked"
        self.s.caller_name = self.s.caller_name or name
        when = f"{sch.fmt_day(start.date())} at {sch.fmt_time(start)}"
        self._notify(f"📅 New appointment: {service.name}, {when}, {name}{' ' + phone if phone else ''} (call #{self.s.call_id}).")
        if self.s.calendar is not None:
            self.s._background(self._calendar_event(appt, service, name, phone))
        return f"BOOKED: {service.name} on {when} for {name}. Tell the caller it is confirmed."

    async def _calendar_event(self, appt: dict, service, name: str, phone: str | None) -> None:
        try:
            start = sch.datetime.fromisoformat(appt["start"])
            await self.s.calendar.create_event(start, sch.datetime.fromisoformat(appt["end"]),
                                               summary=f"{service.name}: {name}",
                                               description=f"Booked by phone (call #{self.s.call_id}). Phone: {phone or '-'}")
        except Exception as exc:
            logger.warning("Calendar copy of the appointment failed: %s", exc)

    def _notify(self, text: str) -> None:
        """Tell the owner and the staff on WhatsApp (if a channel is set up)."""
        if not self.s.hub.available():
            return
        self.s._owner(text)
        for raw in (self.biz.get("staff_whatsapp") or "").split(","):
            number = normalize_phone(raw)
            if number and number != normalize_phone(self.profile.owner_whatsapp):
                self.s.hub.send_owner_later(text, to=number)

    async def handoff(self, reason: str) -> str | None:
        target = normalize_phone(self.biz.get("staff_phone") or "") or normalize_phone(self.profile.owner_phone)
        if self.s.transfer_fn is not None and target and self.profile.tool("transfer"):
            await self.s._speak_fixed(prompts.transfer_line(self.s.language, profile=self.profile))
            try:
                if await self.s.transfer_fn(target):
                    self.s.outcome, self.s.ended, self.s.state = "transferred", True, "ENDED"
                    self._notify(f"📲 Call #{self.s.call_id}{self.s.caller_label} transferred to staff: {reason}")
                    return None
            except Exception as exc:
                logger.warning("Transfer failed: %s", exc)
        said = " / ".join(m["content"] for m in self.s.history if m["role"] == "user" and not m["content"].startswith("TOOL RESULT"))
        self._notify(f"🙋 Call #{self.s.call_id}{self.s.caller_label} needs a person: {reason}\nCaller said: {said[:600]}")
        self.s._rec("message_taken", call_id=self.s.db_id, message=f"Handoff: {reason}. {said[:1500]}")
        self.s.outcome = "handoff"
        number = self.s.caller_number or "their number"
        return f"Staff have been told and will call the caller back on {number} soon. Tell the caller this kindly."

    async def take_message(self, message: str) -> str:
        message = message.strip() or " / ".join(self.s.caller_lines)
        self.s._rec("message_taken", call_id=self.s.db_id, message=message[:2000] or "(nothing)")
        self._notify(f"📝 Message from call #{self.s.call_id}{self.s.caller_label}: {message[:800]}")
        if self.s.outcome is None:
            self.s.outcome = "message"
        return "Message saved for the staff. Tell the caller they will be called back, and ask if there is anything else."

    # ---------------- after the call ----------------
    def after_call(self) -> None:
        if not (self.biz.get("followup_enabled") and self.profile.tool("followup") and self.s.caller_number):
            return
        # follow up when the caller did not get what they needed: hung up before talking, a message or handoff
        missed = self.s.turns == 0 or self.s.outcome in ("message", "handoff", "max_duration")
        if not missed or self.s.outcome in ("booked", "transferred", "blocked"):
            return
        self.s._background(self._send_followup())

    async def _send_followup(self) -> None:
        from backend.services.channels import send_sms

        text = followup_text(self.profile)
        try:
            await send_sms(self.s.caller_number, text)
            self.s._rec("audit", action="followup_sent", details={"call_id": self.s.db_id, "to": self.s.caller_number})
        except Exception as exc:
            logger.warning("Follow-up SMS not sent: %s", exc)

