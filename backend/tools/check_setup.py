"""
Live setup check: tests every key and service in .env for real and says what to fix.

    python -m backend.tools.check_setup            # everything
    python -m backend.tools.check_setup --send     # also sends you one WhatsApp test message

Read-only except --send: nothing is booked, no email is sent, no call is made.
Secrets are never printed. Exit code 0 = no failures (warnings are fine).
"""

import argparse
import asyncio
import sys
import time

from backend.config import BASE_DIR, settings

OK, WARN, FAIL, SKIP = "PASS", "WARN", "FAIL", "SKIP"
results: list[tuple[str, str, str]] = []


def report(name: str, status: str, detail: str = "") -> None:
    results.append((name, status, detail))
    mark = {OK: "✅", WARN: "⚠️ ", FAIL: "❌", SKIP: "➖"}[status]
    print(f"{mark} {name:<26} {detail}", flush=True)


def short(exc: Exception) -> str:
    return f"{type(exc).__name__}: {str(exc).splitlines()[0][:160]}" if str(exc) else type(exc).__name__


# ---------------- checks ----------------
def check_env() -> None:
    env = BASE_DIR / ".env"
    if env.exists():
        report(".env file", OK, str(env))
    else:
        report(".env file", FAIL, "missing: copy .env.example to .env")
    missing = [k for k in ("GROQ_API_KEY", "SECRET_KEY", "OWNER_NAME", "AGENT_NAME")
               if not getattr(settings, k) or getattr(settings, k) == "the owner"]
    report("Required settings", FAIL if missing else OK, f"empty: {', '.join(missing)}" if missing else "GROQ_API_KEY, SECRET_KEY, names")
    if not settings.ENCRYPTION_KEY:
        report("ENCRYPTION_KEY", WARN, "empty: SECRET_KEY is used to encrypt stored secrets")


async def check_groq() -> None:
    from backend.services.llm import OpenAILikeLLMProvider

    if not settings.llm_api_key:
        report("Groq LLM", FAIL, "GROQ_API_KEY is empty (console.groq.com/keys)")
        return
    try:
        t = time.perf_counter()
        reply = await OpenAILikeLLMProvider().generate([{"role": "user", "content": "Reply with the single word OK."}])
        ms = (time.perf_counter() - t) * 1000
        report("Groq LLM", OK if reply.strip() else WARN, f"{settings.LLM_MODEL} answered in {ms:.0f} ms")
    except Exception as exc:
        hint = " (model retired? check console.groq.com/docs/models)" if "404" in str(exc) else ""
        report("Groq LLM", FAIL, short(exc) + hint)


async def check_stt_tts() -> None:
    from backend.pipeline.audio import decode_to_pcm16, pcm16_to_wav
    from backend.services.stt import get_stt_provider
    from backend.services.tts import EdgeTTSProvider, get_tts_provider

    audio = None
    try:
        t = time.perf_counter()
        audio = await EdgeTTSProvider().synthesize("Hello, this is a setup test.", voice=settings.TTS_VOICE_EN)
        report("Edge voice", OK, f"{len(audio) // 1024} KB in {(time.perf_counter() - t) * 1000:.0f} ms")
    except Exception as exc:
        hint = "  → pip install -U edge-tts  (old versions get 403)" if "403" in str(exc) else " (needs internet to speech.platform.bing.com)"
        report("Edge voice", FAIL, short(exc) + hint)
    if settings.TTS_PROVIDER.lower() != "edge":
        try:
            provider = get_tts_provider()
            data = await provider.synthesize("नमस्ते, यह एक टेस्ट है।")
            report(f"{settings.TTS_PROVIDER} voice", OK if not isinstance(provider, EdgeTTSProvider) else WARN,
                   f"{len(data) // 1024} KB" + (" (fell back to Edge: key missing)" if isinstance(provider, EdgeTTSProvider) else ""))
        except Exception as exc:
            report(f"{settings.TTS_PROVIDER} voice", FAIL, short(exc) + " (Cloud Text-to-Speech API enabled? billing on?)")
    if not settings.GROQ_API_KEY:
        report("Groq speech-to-text", SKIP, "GROQ_API_KEY is empty")
        return
    try:
        if audio is None:  # no test voice: send a second of silence just to check the key and model
            wav = pcm16_to_wav(b"\x00\x00" * 16000, 16000)
            text = await get_stt_provider().transcribe(wav, "check.wav")
            report("Groq speech-to-text", OK, "key and model work (tested with silence: the voice test failed)")
            return
        wav = pcm16_to_wav(decode_to_pcm16(audio, 16000), 16000)
        t = time.perf_counter()
        text = await get_stt_provider().transcribe(wav, "check.wav")
        ms = (time.perf_counter() - t) * 1000
        heard = "setup" in text.lower() or "test" in text.lower()
        report("Groq speech-to-text", OK if heard else WARN, f'heard "{text.strip()[:60]}" in {ms:.0f} ms')
    except Exception as exc:
        report("Groq speech-to-text", FAIL, short(exc))


async def check_vad() -> None:
    try:
        from backend.pipeline.vad import load_vad

        vad = load_vad()
        report("Voice detection (VAD)", OK if vad.name.lower().startswith("silero") else WARN,
               vad.name + ("" if vad.name.lower().startswith("silero") else " (Silero model not downloaded; energy fallback)"))
    except Exception as exc:
        report("Voice detection (VAD)", WARN, short(exc))


def latest_migration() -> str | None:
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        return ScriptDirectory.from_config(Config(str(BASE_DIR / "alembic.ini"))).get_current_head()
    except Exception:
        return None


async def check_db() -> None:
    from sqlalchemy import text

    from backend.db.base import dispose_engine, get_engine

    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("select 1"))
            try:
                version = (await conn.execute(text("select version_num from alembic_version"))).scalar()
            except Exception:
                version = None
        head = latest_migration()
        if version is None:
            report("Database", FAIL, "connected, but no tables: run  python -m alembic upgrade head")
        elif head and version != head:
            report("Database", FAIL, f"at migration {version}, latest is {head}: run  python -m alembic upgrade head")
        else:
            report("Database", OK, f"connected, migrations up to date ({version})")
    except Exception as exc:
        report("Database", FAIL, short(exc) + "  → docker compose up -d db (port 5433)")
    finally:
        await dispose_engine()


async def check_twilio(send: bool) -> None:
    from backend.services.llm import get_http_client

    sid, token = settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN
    if not (sid and token):
        report("Twilio account", FAIL, "TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN empty")
        return
    try:
        r = await get_http_client().get(f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json", auth=(sid, token))
        if r.status_code != 200:
            report("Twilio account", FAIL, f"HTTP {r.status_code}: wrong SID or auth token")
            return
        data = r.json()
        report("Twilio account", OK, f"{data.get('status')} ({data.get('type')})")
    except Exception as exc:
        report("Twilio account", FAIL, short(exc))
        return
    channels = [c.strip() for c in settings.RELAY_CHANNEL.split(",") if c.strip()]
    if "twilio_whatsapp" not in channels:
        report("WhatsApp relay", FAIL, f"RELAY_CHANNEL={settings.RELAY_CHANNEL!r}: set it to twilio_whatsapp")
    elif not settings.OWNER_WHATSAPP:
        report("WhatsApp relay", FAIL, "OWNER_WHATSAPP empty (your number with +91)")
    elif send:
        from backend.services.channels import TwilioWhatsAppChannel

        try:
            msg_sid = await TwilioWhatsAppChannel().send("✅ Setup check: your voice agent can reach you on WhatsApp.")
            # Twilio accepts the message first and delivers it later: ask what happened to it
            status, code = "unknown", None
            for _ in range(5):
                await asyncio.sleep(2)
                m = (await get_http_client().get(
                    f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages/{msg_sid}.json", auth=(sid, token))).json()
                status, code = m.get("status"), m.get("error_code")
                if status in ("delivered", "read", "failed", "undelivered"):
                    break
            hints = {63015: "you have not joined the sandbox (or it expired): send your join code to +1 415 523 8886",
                     63016: "outside the 24-hour window: send any message (or the join code) to +1 415 523 8886 first",
                     63038: "Twilio trial daily message limit reached: wait until tomorrow or upgrade the account"}
            if status in ("failed", "undelivered"):
                report("WhatsApp relay", FAIL, f"Twilio could not deliver (error {code}): {hints.get(code, 'see Twilio Console > Monitor > Logs > Messaging')}")
            elif status in ("delivered", "read"):
                report("WhatsApp relay", OK, f"test message {status} to {settings.OWNER_WHATSAPP[:-4]}****")
            else:
                report("WhatsApp relay", WARN, f"Twilio status '{status}' after 10 s: check your phone and Twilio Console > Monitor > Logs")
        except Exception as exc:
            hint = " (sandbox expired? send your join code to +1 415 523 8886 again)" if "63015" in str(exc) or "63016" in str(exc) else ""
            report("WhatsApp relay", FAIL, short(exc) + hint)
    else:
        report("WhatsApp relay", OK, "configured (run with --send to receive a test message)")
    for name in ("TWILIO_PHONE_NUMBER", "TWILIO_SMS_FROM"):
        if not getattr(settings, name):
            report(name, SKIP, "optional: phone calls / follow-up SMS need a paid Twilio number")


async def check_public_url() -> None:
    from backend.services.llm import get_http_client

    url = settings.PUBLIC_BASE_URL.rstrip("/")
    if not url:
        report("PUBLIC_BASE_URL", FAIL, "empty: run  ngrok http 8000  and paste the https URL")
        return
    if url.endswith("/") or not url.startswith("https://"):
        report("PUBLIC_BASE_URL", WARN, "should start with https:// and have no trailing /")
    try:
        r = await get_http_client().get(f"{url}/health", headers={"ngrok-skip-browser-warning": "1"}, timeout=10)
        if r.status_code == 200:
            report("PUBLIC_BASE_URL", OK, f"{url}/health reaches this backend")
        else:
            report("PUBLIC_BASE_URL", WARN, f"HTTP {r.status_code}: is the backend running and ngrok pointing at port 8000?")
    except Exception as exc:
        report("PUBLIC_BASE_URL", WARN, short(exc) + " (start the backend and ngrok, then re-run)")
    report("Twilio sandbox webhook", OK, f"set 'When a message comes in' to {url}/webhooks/twilio-whatsapp (POST)")


async def check_google() -> None:
    from backend.tools import scheduling as sch
    from backend.tools.calendar import GoogleCalendar, load_service_account

    if not settings.GOOGLE_SERVICE_ACCOUNT_FILE:
        report("Google Calendar", SKIP, "GOOGLE_SERVICE_ACCOUNT_FILE empty (calendar features off)")
        return
    path = BASE_DIR / settings.GOOGLE_SERVICE_ACCOUNT_FILE
    if path.exists() and path.stat().st_size == 0:
        report("Google Calendar", FAIL, f"{path.name} is empty (0 bytes): download the JSON key again and save it over this file")
        return
    sa = load_service_account(settings.GOOGLE_SERVICE_ACCOUNT_FILE)
    if not sa:
        report("Google Calendar", FAIL, f"{path.name} not found or not valid JSON: download the service-account key into the project folder")
        return
    if not settings.GOOGLE_CALENDAR_ID:
        report("Google Calendar", FAIL, f"GOOGLE_CALENDAR_ID empty: your Gmail address; share the calendar with {sa.get('client_email')}")
        return
    try:
        start = sch.now()
        busy = await GoogleCalendar(sa, settings.GOOGLE_CALENDAR_ID).busy(start, start + sch.timedelta(days=1))
        report("Google Calendar", OK, f"read {settings.GOOGLE_CALENDAR_ID}: {len(busy)} busy block(s) in the next 24 h")
    except Exception as exc:
        report("Google Calendar", FAIL, short(exc) + f"  → share the calendar with {sa.get('client_email')} (Make changes to events)")


async def check_gmail() -> None:
    from backend.tools.gmail import GmailClient

    if not (settings.GMAIL_ADDRESS and settings.GMAIL_APP_PASSWORD):
        report("Gmail", WARN, "GMAIL_ADDRESS / GMAIL_APP_PASSWORD empty: no email context, confirmations or login codes")
        return
    try:
        await asyncio.wait_for(GmailClient(settings.GMAIL_ADDRESS, settings.GMAIL_APP_PASSWORD).search(["test"], days=1, limit=1), 25)
        report("Gmail", OK, f"logged in as {settings.GMAIL_ADDRESS}")
    except Exception as exc:
        report("Gmail", FAIL, short(exc) + " (2-Step Verification on? 16-letter app password, not your normal password)")


def check_production() -> None:
    if settings.APP_ENV == "development":
        report("Dashboard login", OK, "development mode: no login on this laptop")
    elif not (settings.GMAIL_ADDRESS and settings.GMAIL_APP_PASSWORD) and not settings.DASHBOARD_PASSWORD:
        report("Dashboard login", FAIL, "production mode needs Gmail (to email login codes) or DASHBOARD_PASSWORD")
    else:
        report("Dashboard login", OK, f"{settings.APP_ENV} mode, sign-up {'open' if settings.ALLOW_SIGNUP else 'closed'}")


async def main(send: bool) -> int:
    print(f"\nChecking setup in {BASE_DIR}\n")
    check_env()
    await check_db()
    await check_groq()
    await check_stt_tts()
    await check_vad()
    await check_twilio(send)
    await check_public_url()
    await check_google()
    await check_gmail()
    check_production()
    from backend.services.llm import close_http_client

    await close_http_client()
    fails = [r for r in results if r[1] == FAIL]
    warns = [r for r in results if r[1] == WARN]
    print(f"\n{len(results) - len(fails) - len(warns)} passed, {len(warns)} warnings, {len(fails)} failed.")
    if fails:
        print("Fix the ❌ lines above, then run this again.")
    return 1 if fails else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--send", action="store_true", help="also send one WhatsApp test message to OWNER_WHATSAPP")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # emoji on Windows terminals
    sys.exit(asyncio.run(main(parser.parse_args().send)))
