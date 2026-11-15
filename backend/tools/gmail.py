"""
Gmail through an App Password. No Google Cloud project needed.

Setup: turn on 2-Step Verification for your Google account, then create an App Password at
https://myaccount.google.com/apppasswords and put it in GMAIL_APP_PASSWORD.
- search(): recent emails mentioning the caller -> sent to YOU as context, never read aloud.
- send(): booking confirmation emails.
imaplib/smtplib are blocking, so they run in a worker thread.
"""

import asyncio
import email
import imaplib
import logging
import smtplib
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import parsedate_to_datetime

from backend.config import settings

logger = logging.getLogger("ai_voice_agent.gmail")


def _header(value: str | None) -> str:
    return str(make_header(decode_header(value))) if value else ""


class GmailClient:
    IMAP_HOST, SMTP_HOST = "imap.gmail.com", "smtp.gmail.com"

    def __init__(self, address: str, app_password: str):
        self.address = address
        self.password = app_password.replace(" ", "")  # Google shows it in 4 groups

    @classmethod
    def from_settings(cls) -> "GmailClient | None":
        if settings.GMAIL_ADDRESS and settings.GMAIL_APP_PASSWORD:
            return cls(settings.GMAIL_ADDRESS, settings.GMAIL_APP_PASSWORD)
        return None

    def _search_sync(self, query: str, limit: int) -> list[dict]:
        imap = imaplib.IMAP4_SSL(self.IMAP_HOST, timeout=10)
        try:
            imap.login(self.address, self.password)
            imap.select('"[Gmail]/All Mail"', readonly=True)
            # X-GM-RAW = the same search syntax as the Gmail search box
            status, data = imap.uid("search", None, "X-GM-RAW", f'"{query}"')
            if status != "OK" or not data or not data[0]:
                return []
            results = []
            for uid in reversed(data[0].split()[-limit:]):
                status, msg = imap.uid("fetch", uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
                if status != "OK" or not msg or not isinstance(msg[0], tuple):
                    continue
                headers = email.message_from_bytes(msg[0][1])
                try:
                    when = parsedate_to_datetime(headers["Date"]).strftime("%d %b")
                except Exception:
                    when = ""
                results.append({"from": _header(headers["From"]), "subject": _header(headers["Subject"]), "date": when})
            return results
        finally:
            try:
                imap.logout()
            except Exception:
                pass

    async def search(self, terms: list[str], days: int = 30, limit: int = 3) -> list[dict]:
        terms = [t.replace('"', "") for t in terms if t and len(t) >= 3]
        if not terms:
            return []
        query = f"newer_than:{days}d (" + " OR ".join(terms) + ")"
        return await asyncio.to_thread(self._search_sync, query, limit)

    def _send_sync(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self.address, to, subject
        msg.set_content(body)
        with smtplib.SMTP_SSL(self.SMTP_HOST, 465, timeout=15) as smtp:
            smtp.login(self.address, self.password)
            smtp.send_message(msg)

    async def send(self, to: str, subject: str, body: str) -> None:
        await asyncio.to_thread(self._send_sync, to, subject, body)


def format_results(results: list[dict]) -> str:
    return "\n".join(f"• {r['subject'] or '(no subject)'} — {r['from']} ({r['date']})" for r in results)


_gmail: GmailClient | None = None
_loaded = False


def get_gmail() -> GmailClient | None:
    global _gmail, _loaded
    if not _loaded:
        _gmail, _loaded = GmailClient.from_settings(), True
    return _gmail


def gmail_for(profile) -> GmailClient | None:
    """The Gmail of the call's owner (app password stored encrypted per account)."""
    if profile is None:
        return get_gmail()
    if not profile.tool("gmail") or not (profile.gmail_address and profile.gmail_password):
        return None
    if profile.is_default and profile.gmail_address == settings.GMAIL_ADDRESS and profile.gmail_password == settings.GMAIL_APP_PASSWORD:
        return get_gmail()
    return GmailClient(profile.gmail_address, profile.gmail_password)
