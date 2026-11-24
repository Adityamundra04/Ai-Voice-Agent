"""
Relay hub: connects live calls to the owner's chat.

- Keeps the active calls, so a reply from the owner reaches the right one.
- Formats and sends the owner's messages through the configured channels.
Reply routing: "#<code> text" goes to that call; otherwise to the most recent active call.
Multi-user: each call belongs to one owner (session.profile). A reply only reaches calls of the owner
whose WhatsApp number sent it; messages to an owner go to their own number.

Call states (kept on each VoiceSession):
    SCREENING       greeting played, waiting for the caller's name and reason
    WAITING_OWNER   caller turn sent to the owner; RELAY_TIMEOUT_SECS timer running
    SPEAKING_REPLY  the owner's reply is being spoken
    WAITING_CALLER  reply spoken, waiting for the caller
    TAKING_MESSAGE  no reply in time (or /msg)
    ENDED           /end, timeout, or the caller left
"""

import asyncio
import logging
import re

from backend.config import settings
from backend.services.channels import RelayChannel, build_channels

logger = logging.getLogger("ai_voice_agent.relay")

HELP = "Reply here to talk to the caller. /book kal 4pm, /msg, /end, /transfer. /help for all commands."


class RelayHub:
    def __init__(self, channels: list[RelayChannel] | None = None):
        self._channels = channels
        self.sessions: dict = {}  # call_id -> VoiceSession, oldest first
        self._tasks: set[asyncio.Task] = set()

    @property
    def channels(self) -> list[RelayChannel]:
        if self._channels is None:
            self._channels = build_channels()
        return self._channels

    def available(self) -> bool:
        return bool(self.channels)

    # ---------------- calls ----------------
    def register(self, session) -> None:
        self.sessions[session.call_id] = session

    def unregister(self, session) -> None:
        self.sessions.pop(session.call_id, None)

    @staticmethod
    def _owned_by(session, profile) -> bool:
        mine = getattr(session, "profile", None)
        if profile is None:
            return mine is None or mine.is_default
        if mine is None:
            return profile.is_default
        if profile.user_id and mine.user_id:
            return profile.user_id == mine.user_id
        return profile.is_default and mine.is_default

    def latest(self, profile=None):
        active = [s for s in self.sessions.values() if not s.ended and self._owned_by(s, profile)]
        return active[-1] if active else None

    # ---------------- to the owner ----------------
    async def send_owner(self, text: str, to: str | None = None) -> bool:
        ok = False
        for channel in self.channels:
            try:
                await channel.send(text, to=to)
                ok = True
            except Exception as exc:
                logger.error("Relay via %s failed: %s", channel.name, exc)
        return ok

    def send_owner_later(self, text: str, to: str | None = None) -> None:
        """Fire-and-forget (never blocks the audio path)."""
        task = asyncio.create_task(self.send_owner(text, to=to))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def caller_turn_text(self, session, text: str, first: bool) -> str:
        if first:
            return f'📞 Call #{session.call_id}{session.caller_label}: caller says:\n"{text}"\n\n{HELP}'
        return f'#{session.call_id} caller: "{text}"'

    def message_taken_text(self, session, reason: str) -> str:
        said = " / ".join(session.caller_lines) or "(nothing)"
        timeout = getattr(getattr(session, "profile", None), "relay_timeout_s", settings.RELAY_TIMEOUT_SECS)
        why = {"timeout": f"no reply in {int(timeout)} s", "time": "call time limit reached"}.get(reason, "you asked")
        return f'📝 #{session.call_id}: message taken ({why}):\n"{said}"\nCall ended.'

    # ---------------- from the owner ----------------
    async def handle_owner_message(self, text: str, profile=None) -> None:
        """A message from an owner (profile None = the .env owner)."""
        text = text.strip()
        if not text:
            return
        from backend.pipeline import commands

        logger.info(
            "[RELAY] handle_owner_message: text=%s, profile=%s, active_sessions=%d",
            text[:100],
            profile.user_id if profile else "default",
            len([s for s in self.sessions.values() if not s.ended]),
        )
        
        to = None if profile is None or profile.is_default else profile.owner_whatsapp
        if commands.is_global(text):
            self.send_owner_later(await commands.handle(text, profile), to=to)
            return
        target, body = None, text
        m = re.match(r"^#(\w+)\s+(.*)$", text, re.S)
        if m and m.group(1) in self.sessions and self._owned_by(self.sessions[m.group(1)], profile):
            target, body = self.sessions[m.group(1)], m.group(2)
            logger.info("[RELAY] Matched explicit target: call_id=%s", m.group(1))
        target = target or self.latest(profile)
        if target is None:
            logger.warning("[RELAY] No active call found for profile=%s", profile.user_id if profile else "default")
            self.send_owner_later("No active call right now.", to=to)
            return
        logger.info("[RELAY] Delivering to call_id=%s, state=%s, ended=%s", target.call_id, target.state, target.ended)
        target.on_owner_message(body)


async def free_text(arg: str, calendar=None, profile=None) -> str:
    """Owner's free slots for the day named in `arg` (default: today)."""
    from backend.tools import scheduling as sch
    from backend.tools.calendar import calendar_for

    calendar = calendar or calendar_for(profile)
    if calendar is None:
        return "Calendar not connected: connect Google Calendar in the dashboard (or set GOOGLE_CALENDAR_ID in .env)."
    day = sch.find_day(arg) or sch.now().date()
    start, end = (sch.datetime.combine(day, t, sch.tz()) for t in sch.working_hours(profile))
    try:
        busy = await calendar.busy(start, end)
    except Exception as exc:
        return f"Calendar error: {exc}"
    return f"📅 Free {sch.fmt_day(day)}: {sch.fmt_slots(sch.free_slots(day, busy, profile=profile))}"


relay_hub = RelayHub()
