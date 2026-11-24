# Final Project Understanding Report

## 1. What Exactly Is This Project?

**AI Voice Agent** is a **multi-tenant SaaS platform** that provides an AI-powered voice call agent for businesses and professionals in India. It answers incoming phone calls 24/7, conducts natural conversations in Hindi and English, retrieves answers from a knowledge base (RAG), books appointments via Google Calendar, and can relay calls to the owner via WhatsApp for human intervention.

**In simple terms**: It's an AI receptionist that never sleeps, speaks Hindi and English fluently, knows your business inside-out (from uploaded documents), and can transfer calls to you on WhatsApp when needed.

---

## 2. How Does the Entire System Work?

### Complete Flow (Incoming Call)

```
Caller dials Twilio number
         ↓
Twilio → Webhook (/telephony/twilio/incoming) → Returns TwiML with Media Stream URL
         ↓
Twilio opens WebSocket to /ws/telephony/twilio/{token}
         ↓
PhoneBridge accepts stream → Converts 8kHz μ-law → 16kHz float32
         ↓
VoiceSession starts → Plays cached greeting (TTS)
         ↓
┌─────────────────────────────────────────────────────┐
│           CONVERSATION LOOP (per turn)              │
├─────────────────────────────────────────────────────┤
│ 1. Caller speaks → Twilio sends μ-law frames       │
│ 2. PhoneBridge → VoiceSession.on_audio()           │
│ 3. Silero VAD detects speech end → utterance       │
│ 4. Groq Whisper STT → transcript + language detect │
│ 5. BRANCH:                                          │
│    ┌─ PERSONAL MODE (default):                      │
│    │  • Relay transcript to owner via WhatsApp     │
│    │  • Play "One moment..." (cached TTS)          │
│    │  • Owner replies on WhatsApp                   │
│    │  • Webhook → RelayHub → VoiceSession          │
│    │  • LLM rephrases owner reply → TTS → caller   │
│    └─ BUSINESS MODE:                                │
│       • Hybrid RAG search (BM25 + Vector + RRF)    │
│       • Grounded LLM answer with citations         │
│       • OR Tool-calling (book, transfer, message)  │
│       • TTS → caller                                │
│ 6. Barge-in supported at any time (VAD interrupt)  │
└─────────────────────────────────────────────────────┘
         ↓
Call ends (hangup / timeout / /end / transfer)
         ↓
VoiceSession.close() → Saves call, turns, metrics, cost to PostgreSQL
         ↓
Retention job deletes transcripts >180 days (DPDP compliance)
```

### Data Flow Summary

| Layer | Technology | Key Files |
|---|---|---|
| **Telephony** | Twilio Media Streams (WebSocket) | `routes/telephony.py`, `services/telephony.py` |
| **Voice Processing** | Silero VAD (ONNX) + Groq Whisper + GPT-OSS + Edge TTS | `pipeline/vad.py`, `services/stt.py`, `services/llm.py`, `services/tts.py` |
| **Conversation Logic** | VoiceSession state machine | `pipeline/session.py` |
| **Relay** | WhatsApp via Twilio | `pipeline/relay.py`, `services/channels.py`, `routes/webhooks.py` |
| **RAG** | BM25 + pgvector + RRF + Grounded Generation | `services/rag/`, `business/kb.py`, `business/bm25.py` |
| **Business Logic** | Tool-calling agent + Calendar | `business/agent.py`, `tools/calendar.py` |
| **Database** | PostgreSQL + pgvector (25 tables) | `db/models.py`, `db/migrations/` |
| **Frontend** | React + Vite + Three.js + WebSocket | `frontend/src/` |

---

## 3. Complete Technology Stack

| Category | Technology | Version | Purpose |
|---|---|---|---|
| **Backend Framework** | FastAPI | 0.115.0 | Async REST + WebSocket API |
| **Language** | Python | 3.10+ | Type hints, async/await |
| **Database** | PostgreSQL + pgvector | 16 | Relational + vector embeddings |
| **ORM** | SQLAlchemy | 2.0.30 | Async database access |
| **Migrations** | Alembic | 1.13.0 | Schema versioning |
| **Validation** | Pydantic | 2.6+ | Request/response schemas |
| **Frontend Framework** | React | 18.3.1 | SPA UI |
| **Build Tool** | Vite | 5.2.0 | Dev server, bundling |
| **Language** | TypeScript | 5.4.2 | Type safety |
| **Routing** | React Router | 7.18.5 | SPA routing |
| **3D Graphics** | Three.js + @react-three/fiber | 0.162.0 | Landing page visualizations |
| **Animation** | Framer Motion + GSAP | 11.0.25 / 3.12.5 | Transitions, scroll animations |
| **STT** | Groq Whisper | whisper-large-v3-turbo | Speech recognition |
| **LLM** | Groq GPT-OSS | openai/gpt-oss-20b | Conversation + reasoning |
| **TTS (Primary)** | Microsoft Edge TTS | edge-tts 7.2.8 | Free neural voices |
| **TTS (Fallback)** | Google Cloud TTS | WaveNet | 4M chars/mo free |
| **VAD** | Silero VAD | ONNX via onnxruntime | Voice activity detection |
| **Telephony** | Twilio | Media Streams | Voice + WhatsApp + SMS |
| **Calendar** | Google Calendar API | Service account | Appointment booking |
| **Email** | Gmail IMAP/SMTP | App Password | Context search + confirmations |
| **Embeddings** | sentence-transformers | all-MiniLM-L6-v2 (384-dim) | Semantic search |
| **Auth** | HMAC JWT | Stateless | Token-based auth |
| **Containerization** | Docker Compose | Multi-service | Dev + prod deployment |
| **Reverse Proxy** | Caddy | Auto-TLS | Production HTTPS |

---

## 4. What Have I Actually Built?

### ✅ Fully Implemented (Production Ready)

| Feature | Evidence |
|---|---|
| **Core Voice Pipeline** | `pipeline/session.py` - complete STT→LLM→TTS with streaming |
| **Twilio Telephony** | `routes/telephony.py` - webhook + media stream WS |
| **WhatsApp Relay** | `pipeline/relay.py` + `routes/webhooks.py` - bidirectional |
| **Barge-in/Interrupt** | `pipeline/session.py:264` - VAD-based interruption |
| **Hindi/English Detection** | `pipeline/session.py:69` - Devanagari script detection |
| **RAG Ingestion** | `services/rag/embedding/pipeline.py` - PDF→chunk→embed→store |
| **Hybrid Search** | `services/rag/retrieval.py` - BM25 + Vector + RRF |
| **Grounded Generation** | `services/rag/generation.py` - citations + confidence + abstention |
| **Business Mode** | `business/agent.py` - tool-calling receptionist |
| **Appointment Booking** | `business/slots.py` + `tools/calendar.py` - Google Calendar |
| **Multi-tenant SaaS** | All tables have `user_id`, `accounts/profile.py` isolation |
| **Auth System** | `accounts/auth.py` - JWT + roles (owner/admin/staff) |
| **DPDP Compliance** | `accounts/retention.py` - 180-day auto-delete + export/erasure |
| **Frontend Dashboards** | Live call (WS), Push-to-talk (REST), KB management |
| **Production Deployment** | Docker Compose + Caddy + auto-TLS |

### ⚠️ Partially Implemented

| Feature | Status | Missing |
|---|---|---|
| **Exotel Support** | Bridge exists | Webhook route not implemented |
| **OpenAI TTS** | Provider class exists | Not default, not tested |
| **Call Recording** | Column exists | No implementation |
| **Analytics UI** | Metrics API exists | Minimal frontend charts |
| **BM25 Cache** | Works | Invalidation only manual/TTL |

### 📋 Designed But Not Implemented

| Feature | Notes |
|---|---|
| **HNSW Vector Index** | Migration 0004 commented out |
| **Telegram Relay** | Channel interface defined, not implemented |
| **SSO/OAuth** | Only email OTP + admin password |
| **Billing/Subscriptions** | No Stripe integration |
| **Custom Domains** | No white-label support |
| **Recurring Appointments** | Single only |
| **Payment Integration** | No Razorpay/Stripe |

### ❌ Completely Missing

| Feature | Impact |
|---|---|
| **API Rate Limiting** | DoS vulnerability |
| **Structured Logging** | Debugging difficult |
| **Request ID Propagation** | No distributed tracing |
| **WebSocket Heartbeat** | Long connections may drop |
| **CI/CD Pipeline** | Manual deployment only |
| **Frontend Tests** | Zero test files |
| **Error Alerting** | No Sentry/PagerDuty |

---

## 5. System Architecture

### Architectural Pattern: Layered + Event-Driven

```
┌─────────────────────────────────────┐
│         API Layer (Routers)         │  ← HTTP/WebSocket endpoints
├─────────────────────────────────────┤
│       Service Layer (Services)      │  ← Business logic, external APIs
├─────────────────────────────────────┤
│      Pipeline Layer (Voice)         │  ← Real-time conversation engine
├─────────────────────────────────────┤
│      Data Access (SQLAlchemy)       │  ← ORM models, queries
├─────────────────────────────────────┤
│         Database (PostgreSQL)       │  ← Persistent storage
└─────────────────────────────────────┘
```

### Key Architectural Decisions

| Decision | Rationale |
|---|---|
| **Streaming-first voice pipeline** | Sub-second latency via WebSocket media streams |
| **Hybrid RAG (BM25 + Vector + RRF)** | Best of keyword + semantic without external vector DB |
| **Multi-tenant by default** | Every row has `user_id`; single-user works without DB |
| **Cached fixed phrases** | Zero TTS cost/latency for greetings, waiting lines |
| **Relay via WhatsApp** | Owner uses familiar interface; no custom app needed |
| **Tool-calling via ACTION JSON** | Works with any streaming LLM, no function calling API needed |
| **pgvector in PostgreSQL** | No separate vector DB infrastructure |
| **Stateless JWT auth** | Simple, scalable, no session store |

---

## 6. Most Important Source Files (Top 40)

| Rank | File | Responsibility |
|---|---|---|
| 1 | `backend/pipeline/session.py` | **VoiceSession** - core conversation engine (708 lines) |
| 2 | `backend/main.py` | FastAPI app, lifespan, router registration |
| 3 | `backend/config.py` | All settings via Pydantic Settings |
| 4 | `backend/db/models.py` | 25 SQLAlchemy models |
| 5 | `backend/services/llm.py` | Groq LLM streaming provider |
| 6 | `backend/services/tts.py` | Edge/Google/OpenAI TTS with fallback |
| 7 | `backend/services/stt.py` | Groq Whisper STT |
| 8 | `backend/services/telephony.py` | PhoneBridge - Twilio media bridge |
| 9 | `backend/pipeline/relay.py` | RelayHub - WhatsApp ↔ caller routing |
| 10 | `backend/routes/telephony.py` | Twilio webhook + media stream WS |
| 11 | `backend/routes/webhooks.py` | WhatsApp reply webhook |
| 12 | `backend/services/rag/retrieval.py` | Hybrid BM25+Vector+RRF retrieval |
| 13 | `backend/services/rag/generation.py` | Grounded answer with citations |
| 14 | `backend/services/rag/embedding/pipeline.py` | Document ingestion pipeline |
| 15 | `backend/business/agent.py` | BusinessAgent tool-calling loop |
| 16 | `backend/business/kb.py` | KB CRUD + hybrid search |
| 17 | `backend/business/slots.py` | Appointment slot finding/booking |
| 18 | `backend/tools/calendar.py` | Google Calendar integration |
| 19 | `backend/tools/gmail.py` | Gmail IMAP/SMTP |
| 20 | `backend/tools/scheduling.py` | Hindi/English date/time parsing |
| 21 | `backend/accounts/profile.py` | Profile aggregation (.env + DB) |
| 22 | `backend/accounts/auth.py` | JWT tokens + auth dependencies |
| 23 | `backend/accounts/resolve.py` | Multi-user routing (WhatsApp/call → owner) |
| 24 | `backend/db/recorder.py` | Call/event logging + default owner bootstrap |
| 25 | `backend/routes/stream.py` | Browser WebSocket endpoint |
| 26 | `backend/routes/business.py` | Business profile, appointments, KB API |
| 27 | `backend/routes/settings_api.py` | Agent settings management |
| 28 | `backend/routes/account.py` | Data export, erasure, team, audit |
| 29 | `backend/pipeline/vad.py` | Silero VAD + energy fallback |
| 30 | `backend/pipeline/prompts.py` | System prompts + fixed phrases |
| 31 | `backend/services/rag/embedding/providers/sentence_transformers.py` | all-MiniLM-L6-v2 embeddings |
| 32 | `backend/services/rag/chunking/page_aware.py` | Page-aware chunking |
| 33 | `backend/services/channels.py` | WhatsApp/SMS relay channels |
| 34 | `backend/db/base.py` | Async SQLAlchemy engine/session |
| 35 | `backend/accounts/retention.py` | DPDP transcript retention job |
| 36 | `frontend/src/components/LiveCall.jsx` | Live call dashboard (WebSocket) |
| 37 | `frontend/src/components/KnowledgeBase.tsx` | KB management + RAG testing |
| 38 | `frontend/src/services/liveCall.js` | LiveCallClient - WS streaming |
| 39 | `frontend/src/context/AuthContext.jsx` | JWT auth + org switching |
| 40 | `frontend/src/App.jsx` | Push-to-talk dashboard (REST) |

---

## 7. APIs Summary

### Internal APIs (FastAPI)

| Category | Endpoints | Auth |
|---|---|---|
| **Telephony** | `POST /telephony/twilio/incoming`, `WS /ws/telephony/twilio/{token}` | Twilio Signature |
| **Browser WS** | `WS /ws/browser` | JWT token query |
| **WhatsApp** | `POST /webhooks/twilio-whatsapp` | Twilio Signature |
| **Calls** | `GET /api/calls`, `GET /api/calls/{id}` | JWT + role |
| **Contacts** | `GET/POST/PATCH/DELETE /api/contacts` | JWT + role |
| **Settings** | `GET/PUT /api/settings` | JWT + admin |
| **Integrations** | `GET/POST/DELETE /api/integrations/*` | JWT + role |
| **Metrics** | `GET /api/metrics/*` | JWT + role |
| **Business** | `GET/PUT /api/business`, `GET/POST/PATCH /api/appointments/*` | JWT + role |
| **Knowledge Base** | `GET/POST/DELETE /api/kb*`, `POST /api/kb/answer` | JWT + role |
| **Account** | `GET /api/account/export`, `DELETE /api/account`, `GET/POST/DELETE /api/team/*` | JWT + owner/admin |
| **Auth** | `POST /api/auth/*`, `POST /api/admin/login` | Various |

### External APIs Consumed

| Service | Purpose | Auth |
|---|---|---|
| **Groq** | STT (Whisper) + LLM (GPT-OSS) | API Key |
| **Twilio** | Voice media streams, WhatsApp, SMS | Account SID + Auth Token |
| **Edge TTS** | Free neural TTS | None |
| **Google Cloud TTS** | WaveNet fallback | Service Account JWT |
| **Google Calendar** | Free/busy + event creation | Service Account JWT |
| **Gmail** | Search + send | App Password |

---

## 8. How Does the AI Agent Work?

### Conversation Lifecycle

```
1. GREETING (cached TTS)
   "नमस्ते! मैं Riya हूँ, [Owner] की AI असिस्टेंट..."

2. SCREENING (first turn)
   → STT → Language detect → Relay to WhatsApp
   → "एक मिनट, मैं [Owner] को आपका मैसेज भेज रही हूँ।"

3. WAITING_OWNER (relay mode)
   → Owner replies on WhatsApp
   → Webhook → RelayHub → VoiceSession
   → LLM rephrases → TTS → Caller hears

4. CONVERSATION LOOP
   Caller speaks → STT → Language detect
   ├─ Personal: Relay to owner → Owner replies → Rephrase → TTS
   ├─ Business: RAG search → Grounded answer → TTS
   │   └─ If action needed: Tool-calling (book/transfer/message)
   └─ Barge-in anytime: VAD detects → Interrupt → Cancel current TTS

5. CALL END
   Hangup / Timeout / /end / Transfer
   → Save transcript, metrics, cost → Retention job (180 days)
```

### Key AI Behaviors

| Behavior | Implementation |
|---|---|
| **Language Switching** | Per-turn Devanagari detection → TTS voice selection |
| **Barge-in** | VAD detects speech during TTS → `clear` sent to Twilio → Cancel TTS |
| **Relay Rephrasing** | LLM prompt: "Turn owner's typed reply into natural spoken sentence FOR THE CALLER" |
| **RAG Abstention** | Confidence < 0.02 or no results → "I don't have enough information..." + notify owner |
| **Tool Calling** | LLM outputs `ACTION {"tool": "book", ...}` → Parsed → Executed → Result fed back |
| **Spam Detection** | First turn → LLM: "Answer SPAM or OK only" → Warning to owner |

---

## 9. How Does RAG Work?

### Ingestion Pipeline
```
Upload PDF → Validate (≤10MB) → Save to kb_uploads/
         ↓
Extract text (pypdf) → Page metadata preserved
         ↓
Page-aware chunking (800 chars, 100 overlap)
         ↓
SHA-256 content hash (deduplication)
         ↓
Batch embed (all-MiniLM-L6-v2, 384-dim, batch=32)
         ↓
Store in PostgreSQL: kb_documents + kb_chunks (vector(384))
         ↓
Invalidate BM25 cache → Document ready
```

### Retrieval Pipeline
```
Query → BM25 Search (keyword, cached 10min) → Top 20
    ↓
Query → Embed → Vector Search (cosine similarity in Python) → Top 20
    ↓
RRF Fusion (k=10) → Top 8 fused results
    ↓
Filter score ≥ 0.001
    ↓
Build context: [Source 1] doc (p.1): text
    ↓
LLM Generation with citation prompt
    ↓
Parse [Source N] citations → Map to claims
    ↓
Calculate confidence (avg citation scores)
    ↓
Return: Answer + Citations + Confidence + Abstention reason
```

### Voice Agent Integration
```python
# Personal mode (pipeline/session.py:322)
results = await kb.hybrid_search(user_id, query, k=4)
if relevant_chunks:
    rag_context = "Context from Knowledge Base: ..."
    await self._speak_llm(messages + rag_context)

# Business mode (business/agent.py:79)
rag_result = await rag_answer(user_id, query, strategy="hybrid_rrf", top_k=6)
if not rag_result["should_abstain"]:
    await self.s._speak_fixed(rag_result["answer"])  # Direct TTS
else:
    # Notify owner, ask caller to repeat
```

---

## 10. How Does the SaaS Application Work?

### Multi-Tenant Data Model
```
User (owner)
  ├─ AgentProfile (settings, tools, relay config)
  ├─ PhoneNumber (Twilio numbers)
  ├─ Contact (VIP/Blocked)
  ├─ Integration (Google Calendar, Gmail)
  ├─ Call + CallTurn + RelayMessage + Metrics + Cost
  ├─ BusinessProfile (if mode=business)
  │    ├─ Appointment
  │    └─ KB Document → KB Chunk (with embeddings)
  └─ Membership (team members: staff/admin)
```

### Tenant Isolation
- **Every query**: `WHERE user_id = account.user_id`
- **Profile loading**: `load_profile(user_id)` merges `.env` + DB
- **Routing**: `profile_for_whatsapp()` / `profile_for_called_number()` resolve owner
- **Relay**: `RelayHub._owned_by()` ensures messages reach correct call

### User Lifecycle
```
1. Default Owner (.env) → Works without DB
2. Signup (ALLOW_SIGNUP=true) → Email OTP → User + AgentProfile created
3. Business Mode → Create BusinessProfile → Upload KB → Enable tools
4. Team → Invite staff → Membership → Staff login via OTP
5. Admin → Settings → Tools, relay, business config
6. DPDP → Export all data / Erase all data (cascade delete)
```

---

## 11. How Do I Run the Project? (Windows PowerShell)

### Prerequisites
```powershell
# Required: Python 3.10+, Node.js 18+, Docker Desktop
# Verify:
python --version
node --version
docker --version
```

### 1. Start Database
```powershell
cd C:\Users\mundr\OneDrive\Documents\ai-voice-agent
docker compose up -d db
# Wait for: "database system is ready to accept connections"
```

### 2. Run Migrations
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd backend
alembic upgrade head
cd ..
```

### 3. Configure Environment
```powershell
Copy-Item .env.example .env
notepad .env
# REQUIRED: GROQ_API_KEY, SECRET_KEY
# FOR VOICE: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER, OWNER_WHATSAPP, PUBLIC_BASE_URL
```

### 4. Start Backend
```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload --proxy-headers --forwarded-allow-ips "*"
# API: http://localhost:8000
# Docs: http://localhost:8000/docs
```

### 5. Start Frontend
```powershell
cd frontend
npm install
npm run dev
# http://localhost:5173
```

### 6. Test Voice
1. Open http://localhost:5173/app/ptt (Push-to-talk)
2. Click "Start call" → Speak → "Stop call"
3. Check backend logs for latency breakdown

### Production Deploy
```powershell
# Configure .env.prod with DOMAIN, strong passwords
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

---

## 12. What Is Incomplete?

### Critical Gaps (Fix Before Production)
| Gap | File | Effort |
|---|---|---|
| No HNSW vector index | Migration 0004 | 1 day |
| No API rate limiting | All routers | 2 days |
| No structured logging | All services | 3 days |
| VoiceSession monolith | `pipeline/session.py` | 5 days |
| BusinessAgent monolith | `business/agent.py` | 3 days |
| In-memory rate limiting | `accounts/limits.py` | 2 days |

### Feature Gaps
| Feature | Status |
|---|---|
| Exotel webhook | Missing |
| Call recording | Column exists, not implemented |
| HNSW vector index | Migration commented |
| API versioning | Not implemented |
| Frontend tests | Zero test files |
| CI/CD pipeline | Missing |
| Error alerting | Not configured |

### Known Bugs/Risks
| Risk | Location |
|---|---|
| BM25 cache stale after upload | `business/bm25.py` |
| Vector search O(n) in Python | `services/rag/retrieval.py:158` |
| No WebSocket heartbeat | `stream.py`, `telephony.py` |
| Hardcoded DEMO_USER_ID | `KnowledgeBase.tsx:4` |
| `service-account.json` in repo risk | Must verify `.gitignore` |

---

## 13. What Should I Improve? (Priority Ranked)

### 🔴 Critical (Do First)
1. **Add HNSW vector index** - Enables scalable vector search
2. **Add API rate limiting** - Prevents abuse/DoS
3. **Structured JSON logging + request IDs** - Enables debugging
4. **Verify `service-account.json` in `.gitignore`** - Security
5. **Redis-based rate limiting** - Distributed, persistent

### 🟠 High
6. **Split VoiceSession** into `CallHandler`, `SpeechProcessor`, `ResponseGenerator`
7. **Split BusinessAgent** into `ToolCaller`, `RAGResponder`, `StateManager`
8. **Unify chunking logic** - Single source of truth
9. **Improve BM25 cache invalidation** - Auto on upload
10. **Add WebSocket heartbeat** - Prevent silent drops
11. **Implement call recording** - Compliance feature

### 🟡 Medium
12. **Add request ID propagation** - Distributed tracing
13. **Frontend test suite** - Jest + React Testing Library
14. **CI/CD pipeline** - GitHub Actions
15. **Error alerting (Sentry)** - Production monitoring
16. **Content Security Policy** - Frontend security
17. **Exotel webhook** - Alternative telephony
18. **API versioning** - `/api/v1/` prefix

### 🟢 Low
19. **HSTS preload submission**
20. **Container hardening** (non-root, read-only)
21. **Remove legacy code** (`original.css`, `data/*.json`, `bookings` table)
22. **Dark mode / i18n** - Frontend polish
23. **Analytics dashboard UI** - Charts for metrics

---

## 14. What Should I Understand as the Developer?

### Core Concepts to Master

| Concept | Why It Matters |
|---|---|
| **VoiceSession State Machine** | SCREENING → WAITING_OWNER → SPEAKING_REPLY → WAITING_CALLER → ENDED |
| **Streaming Pipeline** | VAD → STT → LLM (stream) → SentenceSplitter → TTS (stream) → Audio |
| **Hybrid RAG** | BM25 (keyword) + Vector (semantic) → RRF → Grounded LLM → Citations |
| **Relay Architecture** | Caller ↔ VoiceSession ↔ RelayHub ↔ WhatsApp ↔ Owner |
| **Tool-Calling via ACTION JSON** | LLM outputs `ACTION {...}` → Parsed → Executed → Result fed back |
| **Tenant Isolation** | Every query filters `user_id`; profile merges `.env` + DB |
| **Fixed Phrase Caching** | Greetings/waiting lines synthesized once → zero latency/cost |

### Critical Files to Know Intimately
1. `backend/pipeline/session.py` - The heart of the voice agent
2. `backend/services/rag/retrieval.py` - How search actually works
3. `backend/services/rag/generation.py` - How answers are grounded
4. `backend/business/agent.py` - Business mode logic
5. `backend/accounts/profile.py` - How settings merge
6. `backend/pipeline/relay.py` - WhatsApp ↔ caller routing

### Common Debugging Scenarios
| Symptom | Check |
|---|---|
| **High latency** | `StageTimer` metrics: STT / LLM TTFT / TTS / First Audio |
| **Wrong language** | Devanagari detection in `_language_of()` |
| **RAG not working** | BM25 cache (`_index`), vector search (no HNSW), score thresholds |
| **Relay not delivering** | `RelayHub._owned_by()`, Twilio signature, `OWNER_WHATSAPP` match |
| **Booking failing** | `booking_problem()`, calendar sharing, timezone |
| **TTS 403 errors** | Edge TTS fallback logic in `services/tts.py` |

### Performance Tuning Knobs
| Parameter | Location | Effect |
|---|---|---|
| `VAD_STOP_SECS` | `.env` | Shorter = faster response, may cut off speakers |
| `LLM_REASONING_EFFORT=low` | `.env` | GPT-OSS specific: faster first token |
| `KB_CHUNK_SIZE/OVERLAP` | `.env` | Smaller = more precise, more chunks |
| `RELAY_TIMEOUT_SECS` | `.env` | How long to wait for owner reply |
| `MAX_HISTORY_TURNS` | `.env` | Context window for LLM |

---

## Final Summary

**You have built a production-grade, multi-tenant AI voice agent platform** with:
- ✅ Real-time voice streaming (Twilio media streams)
- ✅ Hindi/English bilingual conversation
- ✅ RAG with hybrid search + grounded citations
- ✅ Business mode with appointment booking
- ✅ WhatsApp relay for human-in-the-loop
- ✅ Multi-tenant SaaS with DPDP compliance
- ✅ Modern React frontend with 3D visualizations

**Key next steps for production:**
1. Fix the 5 critical gaps (HNSW, rate limiting, logging, session monolith, distributed rate limit)
2. Add monitoring/alerting
3. Set up CI/CD
4. Load test concurrent calls

The architecture is solid, the code is well-organized, and the feature set is impressive for a single codebase. The main work ahead is **operational hardening** and **scaling the vector search**.

---

*Report generated from comprehensive reverse-engineering of the codebase as of 2026-11-23.*