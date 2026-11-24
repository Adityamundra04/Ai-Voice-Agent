# System Architecture

## High-Level System Architecture

```mermaid
flowchart TB
    subgraph User["User / Caller"]
        Caller["📞 Caller"]
        Owner["👤 Owner (WhatsApp)"]
        Admin["🛠️ Admin (Dashboard)"]
    end

    subgraph Frontend["Frontend (React + Vite)"]
        Landing["🌐 Landing Page"]
        PTT["🎤 Push-to-Talk Test"]
        LiveCall["📞 Live Call Dashboard"]
        KB["🧠 Knowledge Base UI"]
        Login["🔐 Login / Admin"]
    end

    subgraph Backend["Backend (FastAPI)"]
        API["🔌 REST API"]
        WS["🔌 WebSocket Server"]
        Telephony["📞 Twilio Telephony"]
        Webhooks["📨 Webhook Handlers"]
        Pipeline["⚡ Voice Pipeline"]
        RAG["🧠 RAG Engine"]
        Business["🏢 Business Logic"]
        Auth["🔐 Auth & Profiles"]
    end

    subgraph Data["Data Layer"]
        PG[("PostgreSQL + pgvector")]
        Redis[("Redis (future)")]
        Files["📁 File Storage (kb_uploads/)"]
    end

    subgraph External["External Services"]
        Twilio["☁️ Twilio (Voice, WhatsApp, SMS)"]
        Groq["☁️ Groq (STT + LLM)"]
        EdgeTTS["☁️ Edge TTS"]
        GoogleTTS["☁️ Google TTS"]
        GCal["📅 Google Calendar"]
        Gmail["📧 Gmail"]
    end

    %% Connections
    Caller -->|Voice Call| Twilio
    Twilio -->|Webhook + Media Stream| Telephony
    Telephony -->|Audio Frames| Pipeline
    Pipeline -->|STT Request| Groq
    Pipeline -->|LLM Request| Groq
    Pipeline -->|TTS Request| EdgeTTS
    Pipeline -->|TTS Fallback| GoogleTTS
    Pipeline -->|RAG Query| RAG
    RAG -->|Vector Search| PG
    RAG -->|BM25 Search| PG
    Pipeline -->|Relay Message| Webhooks
    Webhooks -->|WhatsApp| Twilio
    Twilio -->|WhatsApp| Owner
    Owner -->|Reply| Twilio
    Twilio -->|Webhook| Webhooks
    Webhooks -->|Route to Call| Pipeline

    Admin -->|HTTPS| Landing
    Admin -->|HTTPS| Login
    Admin -->|HTTPS| PTT
    Admin -->|HTTPS| LiveCall
    Admin -->|HTTPS| KB
    Landing -->|API| API
    Login -->|API| Auth
    PTT -->|REST| API
    PTT -->|WS| WS
    LiveCall -->|WS| WS
    KB -->|API| API
    API -->|CRUD| PG
    API -->|Search| RAG
    API -->|Calendar| GCal
    API -->|Email| Gmail
    Pipeline -->|Log Events| PG
    Business -->|Appointments| PG
    Business -->|KB Ops| PG
    RAG -->|Ingest| Files
    RAG -->|Embeddings| PG
```

---

## Frontend-to-Backend Architecture

```mermaid
flowchart LR
    subgraph FE["Frontend (React)"]
        Pages["Pages/Components"]
        State["State (useState/useRef)"]
        AuthCtx["AuthContext (JWT)"]
        APIClient["API Client (fetch)"]
        WSClient["WS Client (LiveCallClient)"]
    end

    subgraph BE["Backend (FastAPI)"]
        Router["APIRouter"]
        Dep["Dependencies\n(current_account, get_session)"]
        Svc["Services\n(LLM, STT, TTS, RAG)"]
        Repo["Repository\n(SQLAlchemy Models)"]
        DB[("PostgreSQL")]
    end

    Pages -->|User Action| State
    State -->|API Call| APIClient
    State -->|WS Connect| WSClient
    AuthCtx -->|Bearer Token| APIClient
    AuthCtx -->|WS Ticket| WSClient

    APIClient -->|HTTP + Auth| Router
    WSClient -->|WS + Token| Router

    Router -->|Validate| Dep
    Dep -->|User/Session| Svc
    Svc -->|Query/Mutate| Repo
    Repo -->|SQL| DB
    DB -->|Rows| Repo
    Repo -->|Models| Svc
    Svc -->|Response| Router
    Router -->|JSON| APIClient
    Router -->|WS Messages| WSClient
```

---

## AI Voice Agent Architecture (Incoming Call Workflow)

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as Twilio
    participant WH as Webhook (/telephony/twilio/incoming)
    participant WS as Media Stream WS (/ws/telephony)
    participant PB as PhoneBridge
    participant VS as VoiceSession
    participant VAD as Silero VAD
    participant STT as Groq Whisper
    participant LLM as Groq GPT-OSS
    participant TTS as Edge TTS
    participant RH as RelayHub
    participant WA as Twilio WhatsApp
    participant O as Owner (WhatsApp)

    C->>T: Dials Twilio number
    T->>WH: POST webhook (call metadata)
    WH->>T: TwiML <Connect><Stream url=wss://...>
    T->>WS: WebSocket connected (media stream)
    WS->>PB: PhoneBridge.run()
    PB->>VS: VoiceSession.start()
    VS->>C: Greeting (TTS cached audio)

    loop Conversation Turn
        C->>T: Speaks
        T->>WS: Media frames (base64 μ-law)
        WS->>PB: _to_pipeline() → 16kHz float
        PB->>VS: on_audio(pcm)
        VS->>VAD: segmenter.push(audio)
        VAD-->>VS: SpeechEnd event (utterance)
        VS->>STT: transcribe(audio)
        STT-->>VS: Text transcript
        VS->>VS: Detect language (hi/en)
        
        alt Relay Mode (default)
            VS->>RH: Send caller text to owner
            RH->>WA: POST WhatsApp message
            WA->>O: WhatsApp notification
            VS->>C: "One moment..." (waiting line)
            
            O->>WA: Replies in WhatsApp
            WA->>Webhook: POST /webhooks/twilio-whatsapp
            Webhook->>RH: handle_owner_message()
            RH->>VS: on_owner_message(text)
            VS->>LLM: Rephrase (if enabled)
            VS->>TTS: Synthesize reply
            TTS-->>VS: MP3 audio
            VS->>PB: _from_session(audio)
            PB->>WS: Media frames (μ-law)
            WS->>T: Audio to caller
            T->>C: Hears agent reply
        else Business Mode (no relay)
            VS->>RAG: hybrid_search(query)
            RAG-->>VS: Relevant chunks
            VS->>LLM: Generate answer (+context)
            LLM-->>VS: Streaming tokens
            VS->>TTS: Synthesize per sentence
            TTS-->>VS: MP3 per sentence
            VS->>PB: Audio chunks
            PB->>WS: Media frames
            WS->>T: Audio stream
            T->>C: Hears answer
        end
    end

    alt Call Ends
        C->>T: Hangs up
        T->>WS: Stop event
        WS->>PB: Close
        PB->>VS: close()
        VS->>DB: Save call, turns, cost, metrics
    else Owner ends via /end
        O->>WA: "/end"
        WA->>Webhook: ...
        Webhook->>RH->>VS: on_owner_message("/end")
        VS->>C: Goodbye (TTS)
        VS->>PB: call_ended
    end
```

### Missing Stages (Identified)
| Stage | Status | Notes |
|---|---|---|
| Call Recording | ❌ Not implemented | `recording_url` column exists in `calls` table |
| Exotel Media Stream | Partial | `PhoneBridge` supports Exotel, but no webhook route |
| HNSW Vector Index | ❌ Not created | Migration has commented HNSW index |
| Real-time Transcript Streaming | Partial | Frontend shows transcript after turn, not streaming |
| Call Transfer (Warm) | ✅ Implemented | Twilio `<Dial>` via `_twilio_transfer` |

---

## RAG Architecture

```mermaid
flowchart TD
    subgraph Ingestion["Ingestion Pipeline"]
        Upload["POST /api/kb/upload\n(PDF, TXT, MD, CSV, DOCX, XLSX)"]
        Validate["File validation\n(type, size ≤10MB)"]
        Extract["Text Extraction\n(pypdf, docx, openpyxl)"]
        Chunk["Page-aware Chunking\n(chunk_size=800, overlap=100)"]
        Embed["Embeddings\n(sentence-transformers/all-MiniLM-L6-v2)"]
        Store["Store in PostgreSQL\nkb_documents + kb_chunks\nembedding vector(384)"]
    end

    subgraph Retrieval["Retrieval Pipeline"]
        Query["User Query\n(voice or text)"]
        BM25["BM25 Search\n(keyword, cached per user)"]
        Vector["Vector Search\n(cosine similarity in Python)"]
        RRF["Reciprocal Rank Fusion\n(k=10, top_k=8)"]
        Context["Context Construction\n[Source N] doc (page): text"]
        LLM["Grounded Generation\n(system prompt + citations)"]
        Answer["Answer + Citations\n(confidence, abstention)"]
    end

    Upload --> Validate
    Validate --> Extract
    Extract --> Chunk
    Chunk --> Embed
    Embed --> Store

    Query --> BM25
    Query --> Vector
    BM25 --> RRF
    Vector --> RRF
    RRF --> Context
    Context --> LLM
    LLM --> Answer

    style Ingestion fill:#e8f5e9
    style Retrieval fill:#e3f2fd
```

### RAG Implementation Details

| Stage | Implementation | File |
|---|---|---|
| **Upload** | `POST /api/kb/upload` multipart, saves to `kb_uploads/` | `backend/routes/business.py:209` |
| **Validation** | MIME type + 10MB limit | `backend/routes/business.py:212` |
| **Extraction** | `extract_text()` - pypdf, python-docx, openpyxl | `backend/business/kb.py:54` |
| **Chunking** | `chunk_text_with_metadata()` - page-aware, paragraph/sentence boundaries | `backend/services/rag/chunking/page_aware.py:118` |
| **Embedding** | `EmbeddingPipeline` → `SentenceTransformersProvider` (384-dim) | `backend/services/rag/embedding/pipeline.py:83` |
| **Storage** | `KBDocument` + `KBChunk` with `embedding vector(384)` | `backend/db/models.py:268` |
| **BM25** | `BM25` class with Hindi/English stopwords, cached 10min | `backend/business/bm25.py:24` |
| **Vector** | `HybridRetriever._vector_search()` - loads all embeddings, computes cosine in Python | `backend/services/rag/retrieval.py:133` |
| **Fusion** | `HybridRetriever._rrf_fusion()` - RRF with k=10 | `backend/services/rag/retrieval.py:251` |
| **Generation** | `GroundedAnswerGenerator` - cites sources, calculates confidence | `backend/services/rag/generation.py:140` |
| **Abstention** | Thresholds: min_score=0.001, confidence_threshold=0.02 | `backend/services/rag/generation.py:56` |

---

## SaaS Architecture

```mermaid
erDiagram
    USER ||--o{ AGENT_PROFILE : "1:1"
    USER ||--o{ PHONE_NUMBER : "1:N"
    USER ||--o{ CONTACT : "1:N"
    USER ||--o{ INTEGRATION : "1:N"
    USER ||--o{ CALL : "1:N"
    USER ||--o{ APPOINTMENT : "1:N"
    USER ||--o{ BUSINESS_PROFILE : "1:1"
    USER ||--o{ KB_DOCUMENT : "1:N"
    USER ||--o{ KB_CHUNK : "1:N"
    USER ||--o{ MEMBERSHIP : "business_id 1:N"
    USER ||--o{ AUDIT_LOG : "1:N"
    USER ||--o{ LOGIN_CODE : "1:N"

    KB_DOCUMENT ||--o{ KB_CHUNK : "1:N"
    CALL ||--o{ CALL_TURN : "1:N"
    CALL ||--o{ RELAY_MESSAGE : "1:N"
    CALL ||--o{ MESSAGE_TAKEN : "1:N"
    CALL ||--o{ BOOKING : "1:N"
    CALL ||--o{ CALL_METRICS : "1:1"
    CALL ||--o{ CALL_COST : "1:1"
    APPOINTMENT }|--o| CALL : "N:1 (optional)"

    MEMBERSHIP {
        string id PK
        string business_id FK
        string email
        string name
        string role "admin|staff"
    }

    USER {
        string id PK
        string name
        string email UK
        string phone
        string whatsapp_number
    }

    AGENT_PROFILE {
        string user_id PK,FK
        string agent_name
        string greeting
        string languages
        string tone
        string rules
        int relay_timeout_s
        json working_hours
        int max_call_s
        string mode "personal|business"
        string default_language
        bool relay_enabled
        bool rephrase
        bool spam_check
        bool vip_auto_transfer
        string working_days
        int meeting_minutes
        json tools
    }

    BUSINESS_PROFILE {
        string user_id PK,FK
        string name
        string category
        string address
        string about
        json hours
        json services
        string fees_note
        int slot_capacity
        bool booking_enabled
        bool faq_enabled
        string staff_phone
        string staff_whatsapp
        bool followup_enabled
        string followup_text
    }

    KB_DOCUMENT {
        string id PK
        string user_id FK
        string filename
        string file_path
        int chars
        int chunks
        string content_hash
        string status
    }

    KB_CHUNK {
        int id PK
        string document_id FK
        string user_id FK
        int idx
        text text
        vector embedding "vector(384)"
        int page_number
        int page_end
        string content_hash
    }
```

### Tenant Isolation Enforcement

| Layer | Mechanism |
|---|---|
| **Database** | Every table has `user_id` column; all queries in routers use `WHERE user_id = account.user_id` |
| **Profile** | `load_profile(user_id)` builds profile from user's own rows only |
| **RAG** | `hybrid_search(user_id, ...)` filters `KBChunk.user_id = user_id` |
| **Relay** | `RelayHub._owned_by()` matches session.profile.user_id to message sender |
| **Calendar/Gmail** | Per-account credentials stored encrypted in `integrations` table |
| **Auth** | JWT contains `uid` (user_id) and `role`; `current_account` dependency validates |

---

## Deployment Architecture

```mermaid
flowchart TB
    subgraph Client["Client"]
        Browser["🌐 Browser\n(React SPA)"]
        Phone["📞 Phone\n(Caller)"]
    end

    subgraph Edge["Edge / Reverse Proxy"]
        Caddy["🔒 Caddy\n(HTTPS, WebSocket proxy)"]
    end

    subgraph Docker["Docker Network"]
        subgraph BackendSvc["Backend Service"]
            API["FastAPI :8000"]
            WS["WebSocket :8000/ws/*"]
        end

        subgraph DBSvc["Database Service"]
            PG["PostgreSQL + pgvector :5432"]
        end
    end

    subgraph External["External APIs"]
        TwilioAPI["Twilio REST + Webhooks"]
        GroqAPI["Groq API"]
        EdgeTTSAPI["Edge TTS"]
        GoogleAPI["Google Calendar/Gmail/TTS"]
    end

    Browser -->|HTTPS/WSS| Caddy
    Phone -->|PSTN| TwilioAPI
    TwilioAPI -->|Webhook| Caddy
    TwilioAPI -->|Media Stream| Caddy
    Caddy -->|HTTP| API
    Caddy -->|WS| WS
    API -->|SQL| PG
    WS -->|SQL| PG
    API -->|HTTPS| TwilioAPI
    API -->|HTTPS| GroqAPI
    API -->|HTTPS| EdgeTTSAPI
    API -->|HTTPS| GoogleAPI
    WS -->|HTTPS| GroqAPI
    WS -->|HTTPS| EdgeTTSAPI
```

### Ports & Services

| Service | Internal Port | External Port | Protocol |
|---|---|---|---|
| Frontend (dev) | 5173 | 5173 | HTTP |
| Backend API | 8000 | 8000 | HTTP |
| Backend WS | 8000 | 8000 | WebSocket |
| PostgreSQL | 5432 | 5433 (host) | TCP |
| Caddy (prod) | 80/443 | 80/443 | HTTP/HTTPS |

### Environment Dependencies

| Variable | Required For | Default |
|---|---|---|
| `GROQ_API_KEY` | STT + LLM | — |
| `SECRET_KEY` | JWT signing | — |
| `TWILIO_ACCOUNT_SID` | Phone + WhatsApp | — |
| `TWILIO_AUTH_TOKEN` | Phone + WhatsApp | — |
| `TWILIO_PHONE_NUMBER` | Incoming calls | — |
| `TWILIO_WHATSAPP_FROM` | WhatsApp relay | `whatsapp:+14155238886` |
| `OWNER_WHATSAPP` | Relay target | — |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | Calendar + Google TTS | `service-account.json` |
| `GOOGLE_CALENDAR_ID` | Calendar | — |
| `GMAIL_ADDRESS` | Gmail search/send | — |
| `GMAIL_APP_PASSWORD` | Gmail search/send | — |
| `DATABASE_URL` | Database | `postgresql+asyncpg://voice:voice@127.0.0.1:5433/voice_agent` |
| `PUBLIC_BASE_URL` | Twilio signature validation | — |

---

## Background Processing

```mermaid
flowchart LR
    subgraph Tasks["Background Tasks (asyncio)"]
        Retention["Transcript Retention\n(daily, deletes >180 days)"]
        RelaySend["Owner Messages\n(fire-and-forget)"]
        CalendarSync["Calendar Events\n(async after booking)"]
        EmailSend["Confirmation Emails\n(async after booking)"]
        FollowupSMS["Follow-up SMS\n(after missed call)"]
        KBReprocess["Document Reprocessing\n(on demand)"]
    end

    subgraph Scheduler["Scheduler"]
        Daily["Daily at 03:00 UTC"]
        EventDriven["Event-driven\n(call events, owner replies)"]
    end

    Daily --> Retention
    EventDriven --> RelaySend
    EventDriven --> CalendarSync
    EventDriven --> EmailSend
    EventDriven --> FollowupSMS
    EventDriven --> KBReprocess
```

### Key Background Tasks

| Task | Trigger | Implementation |
|---|---|---|
| **Transcript Retention** | Daily cron (03:00 UTC) | `backend/accounts/retention.py:run_forever()` |
| **Owner Relay** | Caller turn, owner reply | `RelayHub.send_owner_later()` (fire-and-forget) |
| **Calendar Event** | Successful booking | `BusinessAgent._calendar_event()` |
| **Confirmation Email** | Booking with attendee email | `VoiceSession._send_confirmation()` |
| **Follow-up SMS** | Missed call / message taken | `BusinessAgent.after_call()` → `_send_followup()` |
| **KB Reprocess** | User clicks "Reprocess" | `POST /api/kb/{id}/reprocess` |

---

## Real-Time Communication

```mermaid
sequenceDiagram
    participant Browser
    participant Backend
    participant Twilio

    Note over Browser,Backend: Browser Test Client (/ws/browser)
    Browser->>Backend: WS Connect + token
    Backend->>Browser: {"type": "ready", "vad": "silero", ...}
    loop Voice Conversation
        Browser->>Backend: Binary audio (16kHz PCM16)
        Backend->>Browser: {"type": "user_speaking"}
        Backend->>Browser: {"type": "thinking"}
        Backend->>Browser: {"type": "transcript", "role": "user", "text": "..."}
        Backend->>Browser: {"type": "agent_text", "text": "..."}
        Backend->>Backend: Binary audio (MP3 base64)
        Backend->>Browser: {"type": "audio", "format": "mp3", "data": "..."}
        Backend->>Browser: {"type": "agent_done"}
        Browser->>Backend: {"type": "playback_done"}
    end

    Note over Browser,Twilio: Production Phone Call (/ws/telephony/twilio)
    Twilio->>Backend: WS Connect (media stream)
    Backend->>Twilio: Media frames (μ-law base64)
    Twilio->>Backend: Mark events (playback tracking)
    Backend->>Twilio: Clear (barge-in)
    Twilio->>Backend: Stop (call ended)
```