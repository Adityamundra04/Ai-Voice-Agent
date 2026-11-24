# External API Integrations

## Integration Summary

| Service | Purpose | API Used | Auth Method | Status |
|---|---|---|---|---|
| **Twilio** | Voice calls, WhatsApp, SMS | REST + Webhooks + Media Streams | Account SID + Auth Token | ✅ Complete |
| **Groq** | STT (Whisper) + LLM (GPT-OSS) | OpenAI-compatible REST | API Key | ✅ Complete |
| **Microsoft Edge TTS** | Primary TTS | WebSocket (edge-tts lib) | None (free) | ✅ Complete |
| **Google Cloud TTS** | Fallback TTS (WaveNet) | REST (texttospeech.googleapis.com) | Service Account JWT | ✅ Complete |
| **Google Calendar** | Appointment booking | REST (calendar/v3) | Service Account JWT | ✅ Complete |
| **Gmail** | Email search + send | IMAP/SMTP | App Password | ✅ Complete |
| **OpenAI TTS** | Optional TTS | REST (audio/speech) | API Key | ⚠️ Provider exists, not default |
| **Exotel** | Alternative telephony | Media Streams (similar to Twilio) | TBD | ⚠️ Partial (bridge only) |

---

## Twilio Integration

### Configuration
```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+15551234567
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886  # Sandbox
TWILIO_SMS_FROM=+15551234567  # For follow-up SMS
```

### APIs Used

| Feature | Twilio API | Implementation |
|---|---|---|
| **Incoming Call** | `POST /2010-04-01/Accounts/{Sid}/Calls` webhook | `routes/telephony.py:34` |
| **Media Stream** | WebSocket `wss://media.twilio.com` | `services/telephony.py:35` |
| **WhatsApp Send** | `POST /2010-04-01/Accounts/{Sid}/Messages.json` | `services/channels.py:55` |
| **WhatsApp Receive** | Webhook `POST /webhooks/twilio-whatsapp` | `routes/webhooks.py:43` |
| **SMS Send** | `POST /2010-04-01/Accounts/{Sid}/Messages.json` | `services/channels.py:83` |
| **Call Transfer** | `POST /2010-04-01/Accounts/{Sid}/Calls/{CallSid}.json` with TwiML `<Dial>` | `services/telephony.py:145` |
| **Signature Validation** | HMAC-SHA1 (Twilio spec) | `routes/webhooks.py:28` |

### WhatsApp Sandbox
- **Sandbox Number**: `whatsapp:+14155238886`
- **Join**: Send "join {code}" to sandbox number
- **Expires**: 3 days (must re-join)
- **Production**: Requires approved WhatsApp Business API sender

### Rate Limits
- **WhatsApp Sandbox**: 1 message/3 seconds (enforced in `TwilioWhatsAppChannel.MIN_INTERVAL_SECS`)
- **Voice**: No explicit limit (Twilio account limits apply)
- **SMS**: Account-based limits

### Webhook Signature Validation
```python
def twilio_signature(auth_token: str, url: str, params: dict) -> str:
    data = url + "".join(name + params[name] for name in sorted(params))
    digest = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()
```
Validates both incoming call webhook and WhatsApp reply webhook.

---

## Groq Integration

### Configuration
```env
GROQ_API_KEY=gsk_xxxxxxxxxxxx
STT_MODEL=whisper-large-v3-turbo
STT_LANGUAGE=  # empty = auto, or "hi"/"en"
LLM_API_KEY=   # empty = reuse GROQ_API_KEY
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-20b
LLM_TEMPERATURE=0.4
LLM_MAX_TOKENS=400
LLM_REASONING_EFFORT=low
LLM_TIMEOUT_SECS=15.0
MAX_HISTORY_TURNS=6
```

### APIs Used

| Feature | Endpoint | Implementation |
|---|---|---|
| **STT** | `POST /audio/transcriptions` | `services/stt.py:37` |
| **LLM Chat** | `POST /chat/completions` | `services/llm.py:98` |
| **LLM Streaming** | `POST /chat/completions` (stream=true) | `services/llm.py:108` |

### STT Request
```python
transcription = await client.audio.transcriptions.create(
    file=(filename, audio_bytes),
    model="whisper-large-v3-turbo",
    response_format="json",
    language="hi"  # optional
)
```

### LLM Request
```python
payload = {
    "model": "openai/gpt-oss-20b",
    "messages": [...],
    "temperature": 0.4,
    "max_tokens": 400,
    "stream": true,
    "reasoning_effort": "low"
}
```

### Error Handling
- Timeout: `LLM_TIMEOUT_SECS` (15s) via `httpx.AsyncClient(timeout=...)`
- Retry: None (fail fast, fallback to fixed phrase)
- Rate Limit: Groq handles (returns 429)

---

## Edge TTS Integration

### Configuration
```env
TTS_PROVIDER=edge
TTS_VOICE_HI=hi-IN-SwaraNeural
TTS_VOICE_EN=en-IN-NeerjaNeural
```

### Implementation (`services/tts.py:18`)
```python
class EdgeTTSProvider:
    async def synthesize(self, text: str, voice: str = None) -> bytes:
        import edge_tts
        selected_voice = voice or self.default_voice or settings.voice_for_text(text)
        communicate = edge_tts.Communicate(text, selected_voice)
        audio_buffer = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.write(chunk["data"])
        return audio_buffer.getvalue()
```

### Voices Used
| Language | Voice | Gender |
|---|---|---|
| Hindi | `hi-IN-SwaraNeural` | Female |
| English (India) | `en-IN-NeerjaNeural` | Female |

### Failure Handling
- Microsoft sometimes returns HTTP 403
- On failure: pause Edge for 10 minutes (`EDGE_PAUSE_SECS=600`), use Google TTS
- Cached phrases avoid repeated synthesis

---

## Google Cloud TTS Integration

### Configuration
```env
TTS_PROVIDER=google  # or fallback
GOOGLE_TTS_CREDENTIALS=  # path to service account JSON
GOOGLE_TTS_VOICE_HI=hi-IN-Wavenet-A
GOOGLE_TTS_VOICE_EN=en-IN-Wavenet-A
GOOGLE_SERVICE_ACCOUNT_FILE=service-account.json  # shared
```

### Implementation (`services/tts.py:75`)
```python
class GoogleTTSProvider:
    SCOPE = "https://www.googleapis.com/auth/cloud-platform"
    URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
    
    async def synthesize(self, text: str, voice: str = None) -> bytes:
        # Uses service account JWT for auth
        body = {
            "input": {"text": text},
            "voice": {"languageCode": name[:5], "name": name},
            "audioConfig": {"audioEncoding": "MP3"}
        }
        r = await http_client.post(URL, json=body, headers={"Authorization": f"Bearer {await self.auth.token()}"})
        return base64.b64decode(r.json()["audioContent"])
```

### Service Account Auth (`services/google_auth.py`)
```python
def signed_jwt(sa: dict, scope: str) -> str:
    header = {"alg": "RS256", "typ": "JWT", "kid": sa.get("private_key_id", "")}
    claims = {"iss": sa["client_email"], "scope": scope, "aud": sa["token_uri"], "iat": iat, "exp": iat + 3600}
    unsigned = f"{b64(header)}.{b64(claims)}"
    key = serialization.load_pem_private_key(sa["private_key"].encode(), password=None)
    signature = key.sign(unsigned.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{unsigned}.{b64(signature)}"

async def token(self) -> str:
    r = await http_client.post(sa["token_uri"], data={
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": signed_jwt(self.sa, self.scope)
    })
    return r.json()["access_token"]
```

### Quotas
- **Free Tier**: 4M characters/month (WaveNet)
- **Billing**: Must enable Cloud Billing for API access

---

## Google Calendar Integration

### Configuration
```env
GOOGLE_SERVICE_ACCOUNT_FILE=service-account.json
GOOGLE_CALENDAR_ID=user@gmail.com
WORKING_HOURS=10:00-19:00
WORKING_DAYS=mon,tue,wed,thu,fri,sat
MEETING_MINUTES=30
```

### Setup Required
1. Google Cloud Console → Enable **Google Calendar API**
2. Create Service Account → Download JSON key
3. Share your Google Calendar with service account email (Editor access)

### Implementation (`tools/calendar.py`)
```python
class GoogleCalendar:
    async def busy(self, start, end) -> list[tuple[datetime, datetime]]:
        data = await self._call("POST", "/freeBusy", {
            "timeMin": start.isoformat(), "timeMax": end.isoformat(),
            "timeZone": "Asia/Kolkata", "items": [{"id": self.calendar_id}]
        })
        return [(parse(b["start"]), parse(b["end"])) for b in data["calendars"][self.calendar_id]["busy"]]
    
    async def create_event(self, start, end, summary, description) -> dict:
        return await self._call("POST", f"/calendars/{quote(calendar_id)}/events", {
            "summary": summary, "description": description,
            "start": {"dateTime": start.isoformat(), "timeZone": "Asia/Kolkata"},
            "end": {"dateTime": end.isoformat(), "timeZone": "Asia/Kolkata"},
        })
```

### Per-Account Calendars
- Each account can have own `calendar_id` in `integrations.config`
- Same service account used (must share calendar with it)
- `calendar_for(profile)` returns appropriate `GoogleCalendar` instance

---

## Gmail Integration

### Configuration
```env
GMAIL_ADDRESS=user@gmail.com
GMAIL_APP_PASSWORD=abcd efgh ijkl mnop  # 16-char app password
EMAIL_CONTEXT_DAYS=30
```

### Setup Required
1. Enable 2-Step Verification on Google account
2. Create App Password at https://myaccount.google.com/apppasswords
3. Use "Mail" as app, "Other" as device

### Implementation (`tools/gmail.py`)
```python
class GmailClient:
    async def search(self, terms: list[str], days: int = 30, limit: int = 3) -> list[dict]:
        # IMAP search with X-GM-RAW (Gmail search syntax)
        query = f'newer_than:{days}d ("{" OR ".join(terms)}")'
        # Returns: [{"from": "...", "subject": "...", "date": "DD Mon"}]
    
    async def send(self, to: str, subject: str, body: str):
        # SMTP_SSL to smtp.gmail.com:465
```

### Usage in Voice Agent
- **Search**: On first caller turn, search recent emails mentioning caller name/phone
- **Send**: Booking confirmation emails to attendees
- **Privacy**: Results sent to owner via WhatsApp only, never read to caller

### Per-Account Gmail
- Credentials stored encrypted in `integrations.encrypted_tokens` (Fernet)
- `gmail_for(profile)` returns appropriate `GmailClient`

---

## OpenAI TTS (Optional)

### Configuration
```env
TTS_PROVIDER=openai
TTS_API_KEY=sk-xxx
```

### Implementation (`services/tts.py:42`)
```python
class OpenAITTSProvider:
    async def synthesize(self, text: str, voice: str = "alloy") -> bytes:
        r = await client.post("https://api.openai.com/v1/audio/speech", json={
            "model": "tts-1", "input": text, "voice": voice
        }, headers={"Authorization": f"Bearer {self.api_key}"})
        return r.content
```

### Voices
- `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer`
- Not optimized for Indian languages

---

## Exotel (Partial)

### Current State
- `PhoneBridge` class supports both `twilio` and `exotel` providers
- Media protocol nearly identical (JSON over WebSocket)
- No incoming webhook route implemented

### Required for Full Support
```python
# In routes/telephony.py - add Exotel webhook
@router.post("/telephony/exotel/incoming")
async def exotel_incoming(request: Request):
    # Exotel webhook format differs
    # Return XML with <Stream> similar to Twilio
```

---

## Integration Health & Monitoring

### Health Checks
| Integration | Health Check |
|---|---|
| **Twilio** | Verify webhook signature on each request |
| **Groq** | Implicit via API call success/failure |
| **Edge TTS** | Try synthesis, catch 403, fallback |
| **Google TTS** | `token()` refresh validates credentials |
| **Google Calendar** | `freeBusy` call validates sharing |
| **Gmail** | IMAP login validates credentials |

### Failure Handling
| Integration | Failure Behavior |
|---|---|
| **Twilio Voice** | Call fails, caller hears nothing |
| **Twilio WhatsApp** | Owner notification fails silently, call continues |
| **Groq STT** | Ask caller to repeat |
| **Groq LLM** | Speak "Sorry, could you say that again?" |
| **Edge TTS** | Fallback to Google TTS |
| **Google TTS** | Fallback to Edge TTS |
| **Calendar** | "Calendar not connected" message |
| **Gmail** | Skip email context, continue call |

---

## Required Setup Checklist

| Service | Required Setup |
|---|---|
| **Twilio** | 1. Buy phone number 2. Configure webhook URLs 3. Enable WhatsApp Sandbox |
| **Groq** | 1. Create account 2. Generate API key 3. Add to `.env` |
| **Google Calendar** | 1. Enable Calendar API 2. Create service account 3. Share calendar |
| **Gmail** | 1. Enable 2FA 2. Create App Password 3. Add to `.env` |
| **Google TTS** | 1. Enable Cloud TTS API 2. Enable Billing 3. Use same service account |
| **Edge TTS** | No setup required (free) |