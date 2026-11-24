# Complete Project Structure

## Project Inventory

| Item | Details |
|---|---|
| **Project name** | AI Voice Agent |
| **Project root** | `C:\Users\mundr\OneDrive\Documents\ai-voice-agent` |
| **Main programming languages** | Python 3.10+ (backend), TypeScript/JavaScript (frontend) |
| **Frontend framework** | React 18 + Vite + TypeScript |
| **Backend framework** | FastAPI 0.115 |
| **Database** | PostgreSQL 16 + pgvector |
| **AI/LLM providers** | Groq (Whisper STT, GPT-OSS LLM) |
| **Vector database** | pgvector in PostgreSQL (384-dim, all-MiniLM-L6-v2) |
| **Authentication** | HMAC-signed JWT tokens (stateless) |
| **External APIs** | Twilio (voice, WhatsApp, SMS), Google Calendar, Gmail |
| **Deployment platform** | Docker Compose, Caddy |
| **Package managers** | pip (Python), npm (Node.js) |
| **Main entry points** | `backend/main.py`, `frontend/src/main.jsx` |
| **Total important source files inspected** | ~85 files |

---

## Folder-by-Folder Explanation

### Root Directory (`ai-voice-agent/`)

| File/Folder | Purpose |
|---|---|
| `backend/` | FastAPI application - all server-side logic |
| `frontend/` | React + Vite SPA - user dashboards |
| `deploy/` | Production deployment configs (Caddyfile, Dockerfile) |
| `eval/` | Evaluation harness for latency/accuracy testing |
| `tests/` | Pytest test suite (unit, integration, e2e) |
| `kb_uploads/` | Uploaded knowledge base PDFs (local storage) |
| `storage/` | Per-org KB storage (legacy/local) |
| `data/` | Static JSON data (menu, orders) |
| `alembic.ini` | Alembic migration config |
| `docker-compose.yml` | Local dev stack (PostgreSQL + optional backend) |
| `docker-compose.prod.yml` | Production stack (Caddy + backend + db) |
| `Dockerfile` | Backend container image |
| `pyproject.toml` | Python project config (pytest, ruff) |
| `requirements.txt` | Python dependencies |
| `package.json` | Root npm scripts (delegates to frontend) |
| `.env.example` | Environment variable template |
| `service-account.json` | Google service account key (for Calendar/TTS) |

---

### Backend (`backend/`)

```
backend/
├── __init__.py
├── main.py                    # FastAPI app, lifespan, routers, error handlers
├── config.py                  # Pydantic Settings (.env loading, validation)
├── alembic.ini                # Alembic config (also at root)
├── db/
│   ├── __init__.py
│   ├── base.py                # Async SQLAlchemy engine/session factory
│   ├── models.py              # All ORM models (25+ tables)
│   ├── migrations/            # Alembic migrations (5 versions)
│   └── recorder.py            # Call/event logging, default owner bootstrap
├── accounts/                  # Multi-user auth & profiles
│   ├── __init__.py
│   ├── auth.py                # JWT tokens, current_account dependency
│   ├── profile.py             # Profile aggregation (.env + DB)
│   ├── crypto.py              # Fernet encryption for secrets
│   ├── limits.py              # In-memory rate limiting
│   ├── retention.py           # DPDP transcript deletion job
│   └── resolve.py             # Route WhatsApp/call to correct owner
├── routes/                    # FastAPI routers (API endpoints)
│   ├── __init__.py
│   ├── health.py              # GET /health
│   ├── telephony.py           # Twilio webhook + media stream WS
│   ├── webhooks.py            # WhatsApp reply webhook
│   ├── stream.py              # Browser test client WS (/ws/browser)
│   ├── calls.py               # Call history, transcripts, metrics
│   ├── contacts.py            # VIP/blocked contacts CRUD
│   ├── settings_api.py        # Agent settings (name, tools, relay, etc.)
│   ├── business.py            # Business profile, appointments, KB
│   ├── integrations.py        # Google Calendar/Gmail connect
│   ├── metrics.py             # Latency/cost dashboards
│   └── account.py             # Data export, erasure, team, audit
├── services/                  # External service wrappers
│   ├── __init__.py
│   ├── llm.py                 # Groq/OpenAI-compatible LLM (streaming)
│   ├── stt.py                 # Groq Whisper STT
│   ├── tts.py                 # Edge/Google/OpenAI TTS with fallback
│   ├── telephony.py           # PhoneBridge (Twilio/Exotel media handling)
│   ├── channels.py            # Relay channels (Twilio WhatsApp)
│   ├── google_auth.py         # Service account JWT → access token
│   └── rag/                   # RAG pipeline (see below)
├── pipeline/                  # Real-time voice conversation
│   ├── __init__.py
│   ├── session.py             # VoiceSession (core call logic)
│   ├── prompts.py             # System prompts, fixed phrases
│   ├── relay.py               # RelayHub (owner ↔ caller messaging)
│   ├── understanding.py       # Name/email/phone extraction (regex)
│   ├── audio.py               # PCM16↔float, resample, μ-law, phone sim
│   ├── vad.py                 # Silero VAD (ONNX) + energy fallback
│   ├── text.py                # Sentence splitting, noise detection
│   └── commands.py            # Owner slash-commands (/book, /msg...)
├── business/                  # Business mode logic
│   ├── __init__.py
│   ├── agent.py               # BusinessAgent (tool-calling receptionist)
│   ├── kb.py                  # KB CRUD, hybrid search, ingestion
│   ├── bm25.py                # BM25 keyword search (cached per user)
│   ├── rag_tool.py            # RAG wrapper for voice calls
│   ├── prompts.py             # Business system prompt + tools
│   └── slots.py               # Appointment slot finding/booking
├── tools/                     # Integrations (calendar, gmail, contacts)
│   ├── __init__.py
│   ├── calendar.py            # Google Calendar (service account)
│   ├── gmail.py               # Gmail IMAP/SMTP (app password)
│   ├── contacts.py            # Contact lookup (VIP/blocked)
│   ├── scheduling.py          # Hindi/English day/time parsing
│   ├── check_setup.py         # Config validation helper
│   └── phone_urls.py          # Generate Twilio webhook URLs
├── metrics/                   # Observability
│   ├── __init__.py
│   ├── timing.py              # StageTimer (p50/p95 latency)
│   └── cost.py                # CallCost calculator (INR)
└── tests/                     # Backend tests (see tests/ at root)
```

#### Key Backend Modules

| Module | Responsibility | Key Files |
|---|---|---|
| **Voice Pipeline** | Real-time call handling: VAD→STT→LLM→TTS | `pipeline/session.py`, `pipeline/audio.py`, `pipeline/vad.py` |
| **RAG** | Document ingestion, chunking, embedding, retrieval | `services/rag/`, `business/kb.py`, `business/bm25.py` |
| **Telephony** | Twilio media stream bridge | `services/telephony.py`, `routes/telephony.py` |
| **Relay** | WhatsApp ↔ caller messaging | `pipeline/relay.py`, `services/channels.py`, `routes/webhooks.py` |
| **Business Logic** | Appointments, FAQ, handoff | `business/agent.py`, `business/slots.py` |
| **Multi-tenancy** | User/org/profile isolation | `accounts/profile.py`, `accounts/resolve.py`, `db/models.py` |

---

### Frontend (`frontend/`)

```
frontend/
├── package.json
├── tsconfig.json
├── tsconfig.node.json
├── vite.config.ts
├── index.html
├── public/
│   ├── favicon.svg
│   └── pcm-capture-worklet.js    # AudioWorklet for mic capture
├── src/
│   ├── main.jsx                   # React root, BrowserRouter
│   ├── Root.jsx                   # Routes + AuthProvider
│   ├── App.jsx                    # Push-to-talk dashboard
│   ├── design-tokens.ts           # Design system (colors, spacing, etc.)
│   ├── index.css                  # Global styles + CSS variables
│   ├── animation-utils.ts         # Framer Motion / GSAP helpers
│   ├── context/
│   │   └── AuthContext.jsx        # JWT auth, org switching, WS tickets
│   ├── services/
│   │   ├── voiceApi.js            # REST /api/voice/process (legacy)
│   │   └── liveCall.js            # LiveCallClient (WebSocket streaming)
│   └── components/
│       ├── AppShell.jsx           # Shared layout for /app/* routes
│       ├── StartPage.tsx          # Landing page (marketing)
│       ├── ProjectInquiry.tsx     # Contact form
│       ├── KnowledgeBase.tsx      # KB management + RAG testing UI
│       ├── LiveCall.jsx           # Live call dashboard (WebSocket)
│       ├── Login.tsx              # Email OTP / admin login
│       ├── Hero.tsx / Hero3D.tsx  # 3D landing visuals
│       ├── VoiceVisualizer.jsx    # Orb visualization (call state)
│       ├── MicrophoneButton.jsx   # Push-to-talk button
│       ├── Transcript.jsx         # Live transcript display
│       ├── ChatHistory.jsx        # Conversation history
│       ├── Stats.tsx              # Metrics display
│       ├── DocumentList.tsx       # KB document list
│       ├── DetailDialog.tsx       # Document detail modal
│       ├── Footer.tsx, CTA.tsx, etc.
```

#### Frontend Routes

| Route | Component | Purpose |
|---|---|---|
| `/` | `StartPage` | Marketing landing page |
| `/start-project` | `ProjectInquiry` | Contact/lead form |
| `/app/live` | `LiveCall` | Live call dashboard (WebSocket streaming) |
| `/app/ptt` | `App` | Push-to-talk test client (REST) |
| `/app/kb` | `KnowledgeBase` | KB upload, search, RAG answer testing |

---

### Database Migrations (`backend/db/migrations/versions/`)

| Version | Description | Key Changes |
|---|---|---|
| `0001_initial_tables.py` | Core tables | users, calls, call_turns, contacts, integrations, phone_numbers, bookings, call_costs, call_metrics, messages_taken, relay_messages, audit_log |
| `0002_accounts_and_business_mode.py` | Multi-user + business | login_codes, memberships, business_profiles, kb_documents, kb_chunks, appointments; agent_profiles additions (mode, tools, etc.) |
| `0003_longer_relay_channel_and_audit_actor.py` | Schema tweaks | audit_log.actor VARCHAR(255), relay_messages.channel VARCHAR(40) |
| `0004_add_rag_enhancements.py` | RAG/vector support | kb_chunks.embedding (vector(384)), page_number, page_end, content_hash; kb_documents.content_hash; indexes |
| `0005_kb_file_path_and_status.py` | KB document tracking | kb_documents.file_path, status |

---

### Deployment (`deploy/`)

| File | Purpose |
|---|---|
| `web.Dockerfile` | Frontend production build (nginx) |
| `Caddyfile` | Reverse proxy: HTTPS, WebSocket proxy, static files |

---

### Evaluation (`eval/`)

| File | Purpose |
|---|---|
| `harness.py` | End-to-end latency measurement (STT→LLM→TTS) |
| `latency_report.py` | Statistical analysis (p50, p95, p99) |

---

### Tests (`tests/`)

Comprehensive test suite covering:
- Unit tests for each pipeline component
- Integration tests for RAG ingestion/retrieval
- API tests for all routers
- Voice pipeline simulation tests
- Scheduling/parsing tests (Hindi/English)
- Calendar/Gmail integration tests