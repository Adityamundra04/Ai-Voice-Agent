# Backend Architecture

## Technology Stack

| Component | Version | Purpose |
|---|---|---|
| **Framework** | FastAPI 0.115.0 | Async REST API + WebSocket |
| **Language** | Python 3.10+ | Type hints, async/await |
| **ORM** | SQLAlchemy 2.0.30 (async) | Database models, queries |
| **Migrations** | Alembic 1.13.0 | Schema versioning |
| **Validation** | Pydantic 2.6+ | Request/response schemas |
| **Settings** | Pydantic Settings 2.3+ | `.env` configuration |
| **HTTP Client** | httpx 0.27+ | Async external API calls |
| **ASGI Server** | Uvicorn 0.30+ | Production server |

---

## Application Entry Point

**File: `backend/main.py`**

```python
@asynccontextmanager
async def lifespan(_: FastAPI):
    missing = settings.missing_for_startup()  # Checks GROQ_API_KEY, SECRET_KEY
    if missing:
        logger.warning("Missing settings: %s", missing)
    await recorder.start()           # Boot default owner, start retention task
    retention = asyncio.create_task(run_retention())
    yield
    retention.cancel()
    await recorder.stop()
    await dispose_engine()
    await close_http_client()

app = FastAPI(
    title="AI Voice Call Agent API",
    description="Hindi/English voice call agent with live WhatsApp relay",
    version="0.3.0",
    lifespan=lifespan,
)
```

### Startup Sequence
1. Load `.env` → `Settings` object (`config.py`)
2. Validate required: `GROQ_API_KEY`, `SECRET_KEY`
3. Initialize DB engine + sessionmaker (`db/base.py`)
4. `recorder.start()` → ensures default owner exists in DB
5. Start transcript retention background task
6. Register all routers
7. Add CORS middleware (allows all localhost ports)
8. Add global exception handlers

---

## Router Architecture

```mermaid
flowchart TD
    App[FastAPI App] --> Health[health.py]
    App --> Stream[stream.py /ws/browser]
    App --> Telephony[telephony.py /ws/telephony]
    App --> Webhooks[webhooks.py /webhooks/*]
    App --> Calls[calls.py /api/calls]
    App --> Contacts[contacts.py /api/contacts]
    App --> Settings[settings_api.py /api/settings]
    App --> Integrations[integrations.py /api/integrations]
    App --> Metrics[metrics.py /api/metrics]
    App --> Account[account.py /api/account, /api/team]
    App --> Business[business.py /api/business, /api/appointments, /api/kb]

    %% Auth dependencies
    Health -.->|No auth| Public
    Stream -.->|Token query| Auth
    Telephony -.->|Twilio sig| Auth
    Webhooks -.->|Twilio sig| Auth
    Calls -.->|current_account| Auth
    Contacts -.->|current_account| Auth
    Settings -.->|current_account + require| Auth
    Integrations -.->|current_account| Auth
    Metrics -.->|current_account| Auth
    Account -.->|require(owner/admin)| Auth
    Business -.->|current_account + require| Auth
```

### Router Registration Order (in `main.py:112-122`)
```python
app.include_router(health_router)        # No prefix
app.include_router(stream_router)        # No prefix (/ws/browser)
app.include_router(telephony_router)     # No prefix (/telephony/*, /ws/telephony/*)
app.include_router(webhooks_router)      # Prefix /webhooks
app.include_router(calls_router)         # Prefix /api/calls
app.include_router(contacts_router)      # Prefix /api/contacts
app.include_router(settings_router)      # Prefix /api/settings
app.include_router(integrations_router)  # Prefix /api/integrations
app.include_router(metrics_router)       # Prefix /api/metrics
app.include_router(account_router)       # No prefix (/api/account, /api/team)
app.include_router(business_router)      # No prefix (/api/business, /api/appointments, /api/kb)
```

---

## Request Lifecycle

```mermaid
sequenceDiagram
    participant Client
    participant Middleware as CORS + Error Handlers
    participant Router as APIRouter
    participant Dep as Dependencies
    participant Service as Service Layer
    participant DB as Database
    participant External as External APIs

    Client->>Middleware: HTTP Request
    Middleware->>Router: Route match
    Router->>Dep: current_account / get_session / require(role)
    Dep->>Dep: Validate JWT / Create DB session
    Dep-->>Router: Account + AsyncSession
    Router->>Service: Business logic
    Service->>DB: SQLAlchemy queries
    Service->>External: HTTP calls (Groq, Twilio, Google)
    External-->>Service: Responses
    DB-->>Service: Model instances
    Service-->>Router: Domain objects / Pydantic models
    Router-->>Middleware: JSON response
    Middleware-->>Client: HTTP Response
```

### Dependency Injection

| Dependency | Function | Purpose |
|---|---|---|
| `current_account` | `accounts/auth.py:94` | Returns `Account` from JWT header (or default owner) |
| `require(role)` | `accounts/auth.py:99` | Wrapper that checks `account.at_least(role)` |
| `get_session` | `db/base.py:45` | Yields `AsyncSession` (request-scoped) |
| `load_profile` | `accounts/profile.py:98` | Builds `Profile` from `.env` + DB (cached 30s) |

---

## Service Layer

Services are stateless, instantiated per-request or as singletons:

| Service | File | Responsibility |
|---|---|---|
| **LLMProvider** | `services/llm.py` | Groq/OpenAI-compatible chat completions (streaming) |
| **STTProvider** | `services/stt.py` | Groq Whisper transcription |
| **TTSProvider** | `services/tts.py` | Edge/Google/OpenAI speech synthesis (with fallback) |
| **PhoneBridge** | `services/telephony.py` | Twilio/Exotel media stream ↔ VoiceSession |
| **RelayChannel** | `services/channels.py` | WhatsApp/SMS sending (Twilio) |
| **GoogleCalendar** | `tools/calendar.py` | Free/busy, event creation (service account) |
| **GmailClient** | `tools/gmail.py` | Search + send (IMAP/SMTP, app password) |
| **EmbeddingPipeline** | `services/rag/embedding/pipeline.py` | Document ingestion → chunks → embeddings → DB |
| **HybridRetriever** | `services/rag/retrieval.py` | BM25 + Vector search with RRF |
| **GroundedAnswerGenerator** | `services/rag/generation.py` | LLM answer with citations + confidence |

### Service Factory Pattern
```python
# services/llm.py:128
def get_llm_provider() -> LLMProvider:
    return OpenAILikeLLMProvider()

# services/stt.py:50
def get_stt_provider() -> STTProvider:
    return GroqSTTProvider()

# services/tts.py:155
def get_tts_provider() -> TTSProvider:
    # Returns EdgeTTSProvider, with Google fallback if Edge failed recently
```

---

## Middleware

| Middleware | Purpose |
|---|---|
| **CORS** | Allows all localhost ports + `FRONTEND_URL`; credentials enabled |
| **HTTPException Handler** | Structured error: `{error: {code: "HTTP_XXX", message}}` |
| **ValidationException Handler** | `{error: {code: "VALIDATION_ERROR", message, details}}` |
| **General Exception Handler** | Logs full trace, returns `INTERNAL_SERVER_ERROR` |

---

## Authentication & Authorization

### JWT Token Structure
```python
# accounts/auth.py:59
payload = {
    "uid": user_id,
    "role": role,          # owner | admin | staff
    "email": email,
    "exp": expiry_timestamp
}
token = f"{b64(payload)}.{hmac_sha256(payload)}"
```

### Role Hierarchy
```python
# accounts/auth.py:21
ROLES = {"owner": 3, "admin": 2, "staff": 1}
```
- `owner`: Full access (data export, erasure, team management)
- `admin`: Settings, business profile, KB, appointments
- `staff`: Read-only dashboard, appointments, KB search

### Default Account (No Login Required)
```python
# accounts/auth.py:88
def _default_account() -> Account:
    if not recorder.user_id:
        raise HTTPException(503, "Database not connected")
    return Account(user_id=recorder.user_id, role="owner", email=...)
```
Single-user mode works without any authentication - the `.env` owner is the default.

---

## Exception Handling

```python
# main.py:70-108
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(status_code=exc.status_code, content={
        "error": {"code": f"HTTP_{exc.status_code}", "message": exc.detail}
    })

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    return JSONResponse(status_code=422, content={
        "error": {"code": "VALIDATION_ERROR", "message": "Invalid request parameters.", "details": exc.errors()}
    })

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error("Unhandled server error: %s", exc, exc_info=True)
    return JSONResponse(status_code=500, content={
        "error": {"code": "INTERNAL_SERVER_ERROR", "message": "An unexpected error occurred on the server."}
    })
```

---

## Background Tasks

| Task | Implementation | Trigger |
|---|---|---|
| **Transcript Retention** | `accounts/retention.py:run_forever()` | Daily at 03:00 UTC (configurable `TRANSCRIPT_RETENTION_DAYS=180`) |
| **Relay Send** | `RelayHub.send_owner_later()` | Fire-and-forget from call events |
| **Calendar/Email** | `VoiceSession._background()` | After booking |
| **Follow-up SMS** | `BusinessAgent.after_call()` | After call ends (missed/message/handoff) |

### Retention Job (DPDP Compliance)
```python
# accounts/retention.py
async def run_forever():
    while True:
        await asyncio.sleep(86400)  # 24 hours
        async with sessionmaker() as db:
            cutoff = datetime.now(timezone.utc) - timedelta(days=settings.TRANSCRIPT_RETENTION_DAYS)
            await db.execute(delete(CallTurn).where(CallTurn.started_at < cutoff))
            await db.execute(delete(RelayMessage).where(RelayMessage.sent_at < cutoff))
            await db.execute(delete(MessageTaken).where(MessageTaken.created_at < cutoff))
            await db.commit()
```

---

## Logging & Observability

### Structured Logging
```python
# main.py:28-32
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ai_voice_agent")
```

### Metrics Collection
| Metric | Collector | Storage |
|---|---|---|
| **Latency (p50/p95)** | `StageTimer` (`metrics/timing.py`) | `call_metrics.stages` JSON |
| **Cost (INR)** | `call_cost_inr()` (`metrics/cost.py`) | `call_costs` table |
| **Barge-ins** | `VoiceSession.barge_ins` | `call_metrics.barge_ins` |
| **Token Usage** | `CallUsage` (`metrics/cost.py`) | `call_costs` table |

---

## Configuration Management

**File: `backend/config.py`** - `Settings` class (Pydantic BaseSettings)

### Key Settings Groups

| Group | Prefix | Examples |
|---|---|---|
| **App** | - | `APP_ENV`, `LOG_LEVEL`, `FRONTEND_URL`, `SECRET_KEY` |
| **Owner** | `OWNER_` | `OWNER_NAME`, `OWNER_PHONE`, `OWNER_WHATSAPP`, `AGENT_NAME` |
| **STT/LLM** | `GROQ_`, `LLM_`, `STT_` | `GROQ_API_KEY`, `LLM_MODEL`, `STT_MODEL` |
| **TTS** | `TTS_`, `GOOGLE_TTS_` | `TTS_PROVIDER`, `TTS_VOICE_HI/EN` |
| **VAD** | `VAD_` | `VAD_THRESHOLD`, `VAD_START_SECS`, `VAD_STOP_SECS` |
| **Twilio** | `TWILIO_` | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` |
| **Relay** | `RELAY_` | `RELAY_CHANNEL`, `RELAY_TIMEOUT_SECS`, `RELAY_ENABLED` |
| **Google** | `GOOGLE_` | `GOOGLE_SERVICE_ACCOUNT_FILE`, `GOOGLE_CALENDAR_ID` |
| **Gmail** | `GMAIL_` | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` |
| **Database** | `DATABASE_` | `DATABASE_URL` |
| **Business** | `KB_` | `KB_MAX_UPLOAD_MB`, `KB_CHUNK_SIZE`, `KB_TOP_K` |

### Helper Properties
```python
# config.py:131-163
@property
def llm_api_key(self) -> str:
    return self.LLM_API_KEY or self.GROQ_API_KEY

@property
def cors_origins(self) -> list[str]:
    # Includes FRONTEND_URL + common localhost ports

def voice_for(self, language: str) -> str:
    # Returns appropriate TTS voice for language

def voice_for_text(self, text: str) -> str:
    # Detects Devanagari → Hindi voice, else default

def missing_for_startup(self) -> list[str]:
    # Returns list of required but missing settings
```

---

## Architectural Pattern

The backend follows a **Layered Architecture** with clear separation:

```
┌─────────────────────────────────────┐
│         API Layer (Routers)         │  ← HTTP/WebSocket endpoints, validation
├─────────────────────────────────────┤
│       Service Layer (Services)      │  ← Business logic, external API calls
├─────────────────────────────────────┤
│      Data Access (SQLAlchemy)       │  ← ORM models, queries
├─────────────────────────────────────┤
│         Database (PostgreSQL)       │  ← Persistent storage
└─────────────────────────────────────┘
```

### Cross-Cutting Concerns
| Concern | Implementation |
|---|---|
| **Tenant Isolation** | `user_id` on every table + `current_account` dependency |
| **Profile Aggregation** | `load_profile()` merges `.env` defaults + DB overrides |
| **Caching** | `Profile` cached 30s; `BM25` index cached 10min per user |
| **Rate Limiting** | In-memory `_hits` dict (`accounts/limits.py`) |
| **Encryption** | Fernet (AES-128) for Gmail passwords (`accounts/crypto.py`) |

---

## Missing / Incomplete Backend Features

| Feature | Status | Notes |
|---|---|---|
| **API Rate Limiting** | ❌ | Only caller rate limit exists |
| **Request ID / Tracing** | ❌ | No correlation IDs across services |
| **Health Check Dependencies** | Partial | `/health` returns static; no DB/External checks |
| **OpenAPI Examples** | Partial | Some endpoints missing examples |
| **WebSocket Heartbeat** | ❌ | No ping/pong for long-lived connections |
| **Graceful Shutdown** | Partial | `lifespan` cancels tasks but no drain |
| **Structured Logging (JSON)** | ❌ | Plain text only |