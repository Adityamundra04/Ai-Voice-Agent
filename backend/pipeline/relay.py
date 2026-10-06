"""
Relay hub (SRS RELAY-1..11): connects live calls to the owner's chat.

- Keeps the active calls, so a reply from the owner reaches the right one.
- Formats and sends the owner's messages through the configured channels.
Reply routing: "#<code> text" goes to that call; otherwise to the most recent active call.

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

HELP = "Reply here to talk to the caller. /msg = take a message, /end = end the call."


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

    def latest(self):
        active = [s for s in self.sessions.values() if not s.ended]
        return active[-1] if active else None

    # ---------------- to the owner ----------------
    async def send_owner(self, text: str) -> bool:
        ok = False
        for channel in self.channels:
            try:
                await channel.send(text)
                ok = True
            except Exception as exc:
                logger.error("Relay via %s failed: %s", channel.name, exc)
        return ok

    def send_owner_later(self, text: str) -> None:
        """Fire-and-forget (never blocks the audio path)."""
        task = asyncio.create_task(self.send_owner(text))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def caller_turn_text(self, session, text: str, first: bool) -> str:
        if first:
            return f'📞 Call #{session.call_id}: caller says:\n"{text}"\n\n{HELP}'
        return f'#{session.call_id} caller: "{text}"'

    def message_taken_text(self, session, reason: str) -> str:
        said = " / ".join(session.caller_lines) or "(nothing)"
        why = f"no reply in {int(settings.RELAY_TIMEOUT_SECS)} s" if reason == "timeout" else "you asked"
        return f'📝 #{session.call_id}: message taken ({why}):\n"{said}"\nCall ended.'

    # ---------------- from the owner ----------------
    async def handle_owner_message(self, text: str) -> None:
        text = text.strip()
        if not text:
            return
        target, body = None, text
        m = re.match(r"^#(\w+)\s+(.*)$", text, re.S)
        if m and m.group(1) in self.sessions:
            target, body = self.sessions[m.group(1)], m.group(2)
        target = target or self.latest()
        if target is None:
            self.send_owner_later("No active call right now.")
            return
        target.on_owner_message(body)


relay_hub = RelayHub()
