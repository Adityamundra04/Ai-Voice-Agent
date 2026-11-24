# Product and Features

## Problem Statement

Small businesses and professionals in India miss calls when busy, after hours, or during meetings. They need an AI assistant that:
- Answers calls 24/7 in Hindi and English
- Understands the business context (FAQs, services, pricing)
- Can book appointments, take messages, or transfer to a human
- Notifies the owner via WhatsApp for high-priority calls
- Complies with Indian data privacy (DPDP Act)

## Target Users

| User Type | Description |
|---|---|
| **Solo Professionals** | Doctors, lawyers, consultants, freelancers who miss calls while in meetings |
| **Small Businesses** | Clinics, salons, coaching centers, agencies with 1-10 staff |
| **Enterprise Teams** | Sales/support teams needing call screening and routing |

## Primary Functionality

### 1. Personal Mode (Default)
- Answers calls as "Riya" (configurable AI assistant name)
- Greets caller, asks name and purpose
- Relays caller's message to owner's WhatsApp
- Speaks owner's typed WhatsApp reply back to caller
- Takes message if owner doesn't reply within timeout (default 30s)
- Handles barge-in (caller interrupts agent mid-sentence)
- Language detection: Hindi (Devanagari) ↔ English switching per turn

### 2. Business Mode
- Acts as AI receptionist for a business
- Answers FAQs from uploaded knowledge base (RAG)
- Books appointments (checks Google Calendar, creates events)
- Transfers to staff phone/WhatsApp
- Sends follow-up SMS after missed calls
- Business-specific: hours, services, pricing, address, category

### 3. Knowledge Base (RAG)
- Upload PDF, TXT, MD, CSV, DOCX, XLSX
- Automatic text extraction, chunking, embedding
- Hybrid BM25 + vector search with RRF
- Grounded answers with citations (document, page, score)
- Per-tenant isolation

### 4. WhatsApp Relay
- Caller's words → owner's WhatsApp (Twilio Sandbox)
- Owner replies in WhatsApp → spoken to caller
- Commands: `/book`, `/msg`, `/end`, `/transfer`, `/help`
- VIP auto-transfer, spam detection

### 5. Integrations
- **Google Calendar**: Service account, free/busy, event creation
- **Gmail**: App Password, search recent emails about caller, send confirmations
- **Twilio**: Voice (media streams), WhatsApp, SMS

## Secondary Functionality

| Feature | Description |
|---|---|
| **Contact Management** | VIP (priority relay), Blocked (auto-reject) |
| **Call Analytics** | Latency breakdown (STT/LLM/TTS), cost tracking (INR), transcript retention |
| **Multi-tenant SaaS** | Organizations, memberships, roles (owner/admin/staff) |
| **Admin Dashboard** | Settings, team management, audit log, data export/erasure (DPDP) |
| **Test Clients** | Browser push-to-talk (REST), Live call (WebSocket) |
| **Phone Simulation** | Browser audio → 8 kHz μ-law for testing |

---

## Feature Matrix

| Feature | Implemented | Partially Implemented | Planned | Evidence |
|---|---|---|---|---|
| **Core Voice Pipeline** | ✅ | | | `backend/pipeline/session.py` |
| Twilio Incoming Call Webhook | ✅ | | | `backend/routes/telephony.py:34` |
| Media Stream WebSocket | ✅ | | | `backend/routes/telephony.py:51` |
| Silero VAD (ONNX) | ✅ | | | `backend/pipeline/vad.py` |
| Groq Whisper STT | ✅ | | | `backend/services/stt.py` |
| Groq GPT-OSS LLM (streaming) | ✅ | | | `backend/services/llm.py` |
| Edge TTS (primary) | ✅ | | | `backend/services/tts.py` |
| Google TTS (fallback) | ✅ | | | `backend/services/tts.py:75` |
| Barge-in / Interrupt | ✅ | | | `backend/pipeline/session.py:264` |
| Hindi/English Detection | ✅ | | | `backend/pipeline/session.py:69` |
| **RAG / Knowledge Base** | ✅ | | | |
| PDF/TXT/MD/CSV/DOCX/XLSX Upload | ✅ | | | `backend/business/kb.py:54` |
| Text Extraction (pypdf, python-docx, openpyxl) | ✅ | | | `backend/business/kb.py:54` |
| Page-aware Chunking | ✅ | | | `backend/services/rag/chunking/page_aware.py` |
| sentence-transformers Embeddings | ✅ | | | `backend/services/rag/embedding/providers/sentence_transformers.py` |
| pgvector Storage | ✅ | | | `backend/db/models.py:287` |
| BM25 Keyword Search | ✅ | | | `backend/business/bm25.py` |
| Hybrid BM25+Vector (RRF) | ✅ | | | `backend/services/rag/retrieval.py` |
| Grounded Answer Generation | ✅ | | | `backend/services/rag/generation.py` |
| Citations with Page Numbers | ✅ | | | `backend/services/rag/generation.py:26` |
| Abstention (low confidence) | ✅ | | | `backend/services/rag/generation.py:195` |
| Duplicate Detection (content_hash) | ✅ | | | `backend/services/rag/embedding/pipeline.py:112` |
| Reprocess Document | ✅ | | | `backend/business/kb.py:287` |
| **WhatsApp Relay** | ✅ | | | |
| Twilio WhatsApp Webhook | ✅ | | | `backend/routes/webhooks.py:43` |
| Owner Reply → Caller TTS | ✅ | | | `backend/pipeline/session.py:411` |
| Rephrase Owner Reply | ✅ | | | `backend/pipeline/prompts.py:105` |
| Commands (/book, /msg, /end, /transfer) | ✅ | | | `backend/pipeline/commands.py` |
| VIP Auto-transfer | ✅ | | | `backend/pipeline/session.py:163` |
| Spam Detection (LLM) | ✅ | | | `backend/pipeline/session.py:453` |
| **Business Mode** | ✅ | | | |
| Business Profile CRUD | ✅ | | | `backend/routes/business.py:99` |
| Appointment Booking (Calendar) | ✅ | | | `backend/business/agent.py:287` |
| Slot Finding | ✅ | | | `backend/business/slots.py` |
| Staff Handoff (WhatsApp) | ✅ | | | `backend/business/agent.py:334` |
| Follow-up SMS | ✅ | | | `backend/business/agent.py:370` |
| FAQ from KB (RAG) | ✅ | | | `backend/business/agent.py:79` |
| Tool-calling (ACTION JSON) | ✅ | | | `backend/business/agent.py:31` |
| **Integrations** | ✅ | | | |
| Google Calendar (service account) | ✅ | | | `backend/tools/calendar.py` |
| Gmail (App Password) | ✅ | | | `backend/tools/gmail.py` |
| Contact Lookup (VIP/Blocked) | ✅ | | | `backend/tools/contacts.py` |
| **Multi-tenant SaaS** | ✅ | | | |
| User Registration (OTP) | ✅ | | | `backend/accounts/auth.py` |
| Organizations + Memberships | ✅ | | | `backend/db/models.py:224` |
| Roles (owner/admin/staff) | ✅ | | | `backend/accounts/auth.py:21` |
| Tenant Isolation (user_id on all tables) | ✅ | | | `backend/db/models.py` |
| Settings API (per-account) | ✅ | | | `backend/routes/settings_api.py` |
| Team Management | ✅ | | | `backend/routes/account.py:97` |
| Audit Log | ✅ | | | `backend/db/models.py:203` |
| Data Export / Erasure (DPDP) | ✅ | | | `backend/routes/account.py:50` |
| Transcript Retention Job | ✅ | | | `backend/accounts/retention.py` |
| **Frontend** | ✅ | | | |
| Landing Page | ✅ | | | `frontend/src/components/StartPage.tsx` |
| Push-to-talk Dashboard | ✅ | | | `frontend/src/App.jsx` |
| Live Call Dashboard (WS) | ✅ | | | `frontend/src/components/LiveCall.jsx` |
| Knowledge Base UI | ✅ | | | `frontend/src/components/KnowledgeBase.tsx` |
| Login / Admin Auth | ✅ | | | `frontend/src/components/Login.tsx` |
| 3D Visualizations (Three.js) | ✅ | | | `frontend/src/components/Hero3D.tsx` |
| **Deployment** | ✅ | | | |
| Docker Compose (dev) | ✅ | | | `docker-compose.yml` |
| Docker Compose (prod) | ✅ | | | `docker-compose.prod.yml` |
| Caddy Reverse Proxy | ✅ | | | `deploy/Caddyfile` |
| **Testing** | ✅ | | | |
| Unit Tests | ✅ | | | `tests/test_*.py` |
| Integration Tests | ✅ | | | `tests/test_rag_e2e.py` |
| E2E Voice Tests | ✅ | | | `tests/test_session.py` |

---

## User Journeys

### 1. Solo Professional (Personal Mode)
```
1. User sets up .env with GROQ_API_KEY, Twilio credentials, OWNER_WHATSAPP
2. Runs docker compose up -d db && alembic upgrade head
3. Starts backend + frontend
4. Configures Twilio number webhook → /telephony/twilio/incoming
5. Caller dials Twilio number
6. Agent answers: "Hello, I'm Riya, [Owner]'s AI assistant..."
7. Caller speaks → STT → relayed to WhatsApp
8. Owner replies on WhatsApp → rephrased → TTS → caller hears
9. If no reply in 30s → agent takes message, ends call
10. Call transcript, cost, metrics saved to dashboard
```

### 2. Business Owner (Business Mode)
```
1. User logs into dashboard, creates business profile
2. Uploads FAQ PDFs (pricing, services, policies)
3. Connects Google Calendar (service account)
4. Enables business mode in settings
5. Caller asks: "What's the price of a haircut?"
6. Agent retrieves from KB → "Our haircut is ₹500, 30 minutes"
7. Caller asks: "Book for tomorrow 4pm"
8. Agent checks calendar → offers slots → books → creates Calendar event
9. Confirmation emailed to caller (if email given)
10. Owner notified on WhatsApp
```

### 3. Admin / Team Member
```
1. Owner adds staff via /api/team (email + role)
2. Staff receives login code via email
3. Staff logs in, sees same dashboard (filtered by org)
4. Staff can manage KB, view calls, book appointments
5. Audit log tracks all actions
```

---

## Incomplete / Planned Features

| Feature | Status | Notes |
|---|---|---|
| **Exotel Support** | Partial | Media stream bridge exists (`telephony.py`), but webhook not implemented |
| **Telegram Relay** | Planned | Channel interface exists, not implemented |
| **OpenAI TTS** | Partial | Provider class exists, not wired to default factory |
| **HNSW Vector Index** | Planned | pgvector supports it, migration commented |
| **Multi-language TTS Voices** | Partial | Only hi/en configured; more voices possible |
| **Call Recording** | Planned | `recording_url` column exists, not implemented |
| **Analytics Dashboard** | Partial | Metrics API exists, frontend charts minimal |
| **Webhook Retry/Dead Letter** | Missing | No retry logic for failed Twilio webhooks |
| **Rate Limiting (API)** | Partial | Only caller rate limit; no API rate limiting |
| **SSO / OAuth** | Planned | Only email OTP + admin password |