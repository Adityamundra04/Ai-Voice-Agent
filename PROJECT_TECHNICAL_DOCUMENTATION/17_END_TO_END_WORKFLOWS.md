# End-to-End Workflows

This document traces the complete execution paths for all major user workflows through actual files and functions.

---

## Workflow 1: User Opens Website

**Trigger**: User navigates to `http://localhost:5173`

```mermaid
flowchart TD
    Browser[Browser] --> HTML[index.html]
    HTML --> Vite[Vite Dev Server]
    Vite --> Main[main.jsx]
    Main --> Root[Root.jsx]
    Root --> Router[BrowserRouter]
    Router --> Route[/ → StartPage]
    Route --> StartPage[StartPage.tsx]
    StartPage --> Hero3D[Hero3D.tsx - Three.js]
    StartPage --> Services[Services.tsx]
    StartPage --> Showcase[Showcase.tsx]
    StartPage --> CTA[CTA.tsx]
```

**Files Involved**:
| File | Role |
|---|---|
| `frontend/index.html` | Entry HTML, mounts `#root` |
| `frontend/src/main.jsx` | React bootstrap, StrictMode |
| `frontend/src/Root.jsx` | Routes + AuthProvider |
| `frontend/src/components/StartPage.tsx` | Landing page composition |
| `frontend/src/components/Hero3D.tsx` | Three.js 3D background |

---

## Workflow 2: User Registers and Logs In

**Trigger**: User clicks "Login" → enters email → receives OTP → enters code

```mermaid
sequenceDiagram
    participant User
    participant Login as Login.tsx
    participant AuthCtx as AuthContext
    participant API as Backend API
    participant DB as PostgreSQL
    participant Gmail as Gmail SMTP
    
    User->>Login: Enters email
    Login->>AuthCtx: requestLoginCode(email)
    AuthCtx->>API: POST /api/auth/request-code
    API->>DB: INSERT login_codes (email, code_hash, expires_at)
    API->>Gmail: Send OTP email
    Gmail-->>User: 6-digit code email
    User->>Login: Enters code
    Login->>AuthCtx: verifyLoginCode(email, code)
    AuthCtx->>API: POST /api/auth/verify
    API->>DB: Verify code_hash, check expiry
    API->>DB: INSERT users (if new) + agent_profiles
    API-->>AuthCtx: JWT token
    AuthCtx->>AuthCtx: Decode token → user_id, role
    AuthCtx->>AuthCtx: scheduleRefresh(token)
    AuthCtx->>localStorage: Persist tokens
    AuthCtx-->>App: isAuthenticated = true
```

**Files Involved**:
| File | Function |
|---|---|
| `frontend/src/components/Login.tsx` | Email/code form |
| `frontend/src/context/AuthContext.jsx` | `requestLoginCode`, `verifyLoginCode`, token management |
| `backend/routes/account.py` | `/api/auth/request-code`, `/api/auth/verify` |
| `backend/accounts/auth.py` | `make_token`, `read_token`, `current_account` |
| `backend/tools/gmail.py` | `GmailClient.send()` for OTP |
| `backend/db/models.py` | `LoginCode`, `User`, `AgentProfile` tables |

---

## Workflow 3: User Creates Organization

**Trigger**: Authenticated user creates first organization (or joins via invite)

```mermaid
sequenceDiagram
    participant User
    participant Dashboard
    participant AuthCtx as AuthContext
    participant API as Backend API
    participant DB as PostgreSQL
    
    User->>Dashboard: Clicks "Create Organization"
    Dashboard->>AuthCtx: switchOrganization(org_id) or create
    AuthCtx->>API: POST /api/auth/switch-organization
    API->>DB: INSERT memberships (business_id=owner_uid, email, role=admin)
    API->>DB: UPDATE user agent_profile (if needed)
    API-->>AuthCtx: New JWT with org context
    AuthCtx->>AuthCtx: Update tokens, activeOrgId
    AuthCtx->>localStorage: Persist
    AuthCtx-->>Dashboard: organizations[] updated
```

**Files Involved**:
| File | Role |
|---|---|
| `frontend/src/context/AuthContext.jsx` | `switchOrganization`, `fetchOrganizations` |
| `backend/routes/account.py` | Team management endpoints |
| `backend/db/models.py` | `Membership` table |

---

## Workflow 4: User Configures AI Agent

**Trigger**: User opens Settings → modifies agent name, greeting, tools → saves

```mermaid
sequenceDiagram
    participant User
    participant Settings as Settings UI
    participant API as /api/settings PUT
    participant DB as PostgreSQL
    participant Profile as load_profile()
    
    User->>Settings: Edits agent_name, greeting, tools
    Settings->>API: PUT /api/settings {agent_name, greeting, tools}
    API->>API: validate (greeting must contain "AI")
    API->>DB: UPDATE agent_profiles SET agent_name=..., greeting=..., tools=...
    API->>Profile: invalidate(user_id)  # Clear 30s cache
    API->>DB: INSERT audit_log (action=settings_changed)
    API-->>Settings: Updated profile
    Settings->>User: Shows success
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/routes/settings_api.py` | `PUT /api/settings` validation + update |
| `backend/accounts/profile.py` | `invalidate()`, `load_profile()` |
| `backend/db/models.py` | `AgentProfile` table |
| `backend/accounts/auth.py` | `require("admin")` dependency |

---

## Workflow 5: User Uploads Knowledge Base Document

**Trigger**: User goes to `/app/kb` → selects PDF → clicks Upload

```mermaid
sequenceDiagram
    participant User
    participant KB as KnowledgeBase.tsx
    participant API as /api/kb/upload
    participant Ingest as EmbeddingPipeline
    participant PG as PostgreSQL
    participant FS as kb_uploads/
    
    User->>KB: Selects file (PDF ≤10MB)
    KB->>API: POST multipart/form-data (file)
    API->>FS: Save to kb_uploads/uuid_filename.pdf
    API->>Ingest: ingest_document(document_id, text, filename, user_id, file_path)
    Ingest->>Ingest: extract_text() → chunk_text_with_metadata() → embed()
    Ingest->>PG: INSERT kb_documents (status=processing)
    Ingest->>PG: INSERT kb_chunks (text, embedding vector(384), page_number)
    Ingest->>PG: UPDATE kb_documents (chunks=N, status=ready)
    Ingest->>Ingest: invalidate BM25 cache
    Ingest-->>API: IngestionResult {chunks_created, embeddings_generated}
    API-->>KB: {id, filename, chars, chunks, status, file_path}
    KB->>User: Shows document in list with "Ready (N chunks)"
```

**Files Involved**:
| File | Role |
|---|---|
| `frontend/src/components/KnowledgeBase.tsx` | File upload UI, progress |
| `backend/routes/business.py` | `POST /api/kb/upload` validation |
| `backend/business/kb.py` | `add_document_enhanced()` orchestration |
| `backend/services/rag/embedding/pipeline.py` | `EmbeddingPipeline.process_document()` |
| `backend/services/rag/chunking/page_aware.py` | Page-aware chunking |
| `backend/services/rag/embedding/providers/sentence_transformers.py` | Embeddings |
| `backend/db/models.py` | `KBDocument`, `KBChunk` tables |

---

## Workflow 6: Document Processing & Indexing

**Trigger**: Upload completes (async in background)

```mermaid
flowchart TD
    Upload[Upload Complete] --> Extract[extract_text\npypdf/python-docx/openpyxl]
    Extract --> Chunk[chunk_text_with_metadata\npage-aware, 800/100]
    Chunk --> Hash[SHA-256 per chunk + doc]
    Hash --> Embed[SentenceTransformersProvider.embed\nbatch=32, 384-dim]
    Embed --> Store[INSERT kb_chunks\nembedding vector(384)]
    Store --> Update[UPDATE kb_documents\nchunks=N, status=ready]
    Update --> Invalidate[BM25 cache invalidate]
    Invalidate --> Done[Document Ready for Search]
```

---

## Workflow 7: Customer Calls AI Agent (Personal Mode)

**Trigger**: Caller dials Twilio number

```mermaid
sequenceDiagram
    participant Caller
    participant Twilio
    participant Webhook as /telephony/twilio/incoming
    participant WS as /ws/telephony/twilio
    participant PB as PhoneBridge
    participant VS as VoiceSession
    participant VAD as Silero VAD
    participant STT as Groq Whisper
    participant LLM as Groq GPT-OSS
    participant TTS as Edge TTS
    participant RH as RelayHub
    participant WA as Twilio WhatsApp
    participant Owner
    
    Caller->>Twilio: Dials number
    Twilio->>Webhook: POST (From, To, CallSid)
    Webhook->>Twilio: TwiML <Connect><Stream url=wss://...>
    Twilio->>WS: WebSocket media stream
    WS->>PB: PhoneBridge.run()
    PB->>VS: VoiceSession.start()
    VS->>Caller: Greeting (cached TTS)
    
    loop Conversation
        Caller->>Twilio: Speaks
        Twilio->>WS: Media frames (μ-law base64)
        WS->>PB: _to_pipeline() → 16kHz float
        PB->>VS: on_audio(pcm)
        VS->>VAD: segmenter.push()
        VAD-->>VS: SpeechEnd event
        VS->>STT: transcribe(audio)
        STT-->>VS: Text transcript
        VS->>VS: Detect language (hi/en)
        
        alt Relay Mode
            VS->>RH: Send caller text
            RH->>WA: POST WhatsApp message
            WA->>Owner: WhatsApp notification
            VS->>Caller: "One moment..." (cached)
            
            Owner->>WA: Types reply
            WA->>Webhook: POST /webhooks/twilio-whatsapp
            Webhook->>RH: handle_owner_message()
            RH->>VS: on_owner_message(text)
            VS->>LLM: Rephrase (if enabled)
            LLM-->>VS: Natural sentence
            VS->>TTS: Synthesize
            TTS-->>VS: MP3 audio
            VS->>PB: _from_session(audio)
            PB->>WS: μ-law frames
            WS->>Twilio: Audio stream
            Twilio->>Caller: Hears reply
        end
    end
    
    Caller->>Twilio: Hangs up
    Twilio->>WS: Stop event
    WS->>PB: close()
    PB->>VS: close()
    VS->>DB: Save call, turns, metrics, cost
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/routes/telephony.py` | Twilio webhook + media stream WS |
| `backend/services/telephony.py` | `PhoneBridge` media handling |
| `backend/pipeline/session.py` | `VoiceSession` core logic |
| `backend/pipeline/vad.py` | `SileroVAD` + `VADSegmenter` |
| `backend/services/stt.py` | `GroqSTTProvider` |
| `backend/services/llm.py` | `OpenAILikeLLMProvider` |
| `backend/services/tts.py` | `EdgeTTSProvider` + fallback |
| `backend/pipeline/relay.py` | `RelayHub` message routing |
| `backend/routes/webhooks.py` | WhatsApp reply webhook |
| `backend/services/channels.py` | `TwilioWhatsAppChannel` |

---

## Workflow 8: Customer Asks Question (RAG Retrieval)

**Trigger**: During call, caller asks "What is the consultation fee?"

```mermaid
sequenceDiagram
    participant VS as VoiceSession
    participant RAG as RAG Pipeline
    participant BM25 as BM25 Search
    participant Vector as Vector Search
    participant RRF as RRF Fusion
    participant LLM as Grounded Generator
    participant TTS as Edge TTS
    
    VS->>RAG: hybrid_search(query="consultation fee", k=4)
    RAG->>BM25: Keyword search (cached index)
    RAG->>Vector: Embed query → cosine similarity
    BM25-->>RRF: Top 20 texts + ranks
    Vector-->>RRF: Top 20 chunks + scores
    RRF->>RRF: Fuse scores (k=10)
    RRF-->>RAG: Top 8 fused results
    RAG->>LLM: Generate with context + citation prompt
    LLM->>LLM: "Answer ONLY from context..."
    LLM-->>RAG: Answer + [Source N] citations
    RAG->>RAG: Map citations to claims
    RAG->>RAG: Calculate confidence
    RAG-->>VS: GroundedAnswer {answer, citations, confidence}
    VS->>TTS: Synthesize answer
    TTS-->>VS: MP3 audio
    VS->>Caller: Speaks "The consultation fee is ₹500..."
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/pipeline/session.py` | `_handle_turn()` → `kb.hybrid_search()` |
| `backend/business/kb.py` | `hybrid_search()` wrapper |
| `backend/services/rag/retrieval.py` | `HybridRetriever` (BM25 + Vector + RRF) |
| `backend/business/bm25.py` | `BM25` keyword search |
| `backend/services/rag/generation.py` | `GroundedAnswerGenerator` |
| `backend/services/llm.py` | LLM provider for generation |

---

## Workflow 9: Business Mode - Appointment Booking

**Trigger**: Caller says "Book a consultation for tomorrow 4pm"

```mermaid
sequenceDiagram
    participant VS as VoiceSession
    participant BA as BusinessAgent
    participant LLM as Groq GPT-OSS
    participant Cal as Google Calendar
    participant RH as RelayHub
    participant WA as WhatsApp
    participant Owner
    
    VS->>BA: handle_turn("Book consultation tomorrow 4pm")
    BA->>BA: _looks_like_action() → True
    BA->>LLM: Generate with tools prompt
    LLM-->>BA: ACTION {"tool": "check_slots", "day": "tomorrow", "service": "Consultation"}
    BA->>BA: run_tool(check_slots)
    BA->>Cal: busy(start, end)
    Cal-->>BA: Free slots
    BA-->>LLM: TOOL RESULT "Free for Consultation tomorrow: 4pm, 4:30pm"
    LLM-->>BA: "We have 4pm or 4:30pm. Which works?"
    BA->>VS: Speaks to caller
    
    Caller->>VS: "4pm please"
    VS->>BA: handle_turn("4pm")
    LLM-->>BA: ACTION {"tool": "book", "day": "tomorrow", "time": "4pm", "service": "Consultation", "name": "Rajesh"}
    BA->>BA: run_tool(book)
    BA->>Cal: create_event(...)
    Cal-->>BA: Event created
    BA->>RH: _notify("📅 New appointment: Consultation, Tomorrow 4pm, Rajesh")
    RH->>WA: Send WhatsApp to owner
    BA->>VS: Speaks "Your consultation is booked for tomorrow at 4pm"
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/business/agent.py` | `BusinessAgent` tool-calling loop |
| `backend/business/slots.py` | `free_starts()`, `book()`, `booking_problem()` |
| `backend/tools/calendar.py` | `GoogleCalendar.busy()`, `create_event()` |
| `backend/tools/scheduling.py` | `find_day()`, `find_time()`, `parse_booking()` |
| `backend/pipeline/relay.py` | `RelayHub._notify()` → WhatsApp |

---

## Workflow 10: Owner Receives WhatsApp Notification & Replies

**Trigger**: Owner sees WhatsApp message from caller, types reply

```mermaid
sequenceDiagram
    participant Owner
    participant Twilio
    participant Webhook as /webhooks/twilio-whatsapp
    participant RH as RelayHub
    participant VS as VoiceSession
    participant LLM as Rephrase
    participant TTS as Edge TTS
    
    Owner->>Twilio: Types "Book for 4pm" in WhatsApp
    Twilio->>Webhook: POST form (From=whatsapp:+91..., Body="Book for 4pm")
    Webhook->>Webhook: Validate X-Twilio-Signature
    Webhook->>Webhook: Match From → User.whatsapp_number
    Webhook->>RH: handle_owner_message("Book for 4pm", profile)
    RH->>RH: Parse command? → /book kal 4pm
    RH->>VS: on_owner_message("Book for 4pm")
    VS->>LLM: Rephrase (RELAY_REPHRASE=true)
    LLM-->>VS: "Owner says they will book for 4pm"
    VS->>TTS: Synthesize
    TTS-->>VS: MP3
    VS->>Caller: Speaks rephrased message
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/routes/webhooks.py` | `POST /webhooks/twilio-whatsapp` |
| `backend/pipeline/relay.py` | `RelayHub.handle_owner_message()` |
| `backend/pipeline/commands.py` | Command parsing (`/book`, `/msg`, `/end`) |
| `backend/pipeline/session.py` | `on_owner_message()` → `_speak_owner_reply()` |
| `backend/pipeline/prompts.py` | `owner_reply_prompt()` for rephrasing |
| `backend/services/tts.py` | TTS synthesis |

---

## Workflow 11: Calendar & Gmail Integrations Trigger

### Calendar Event Creation (After Booking)
```mermaid
sequenceDiagram
    participant BA as BusinessAgent
    participant Cal as GoogleCalendar
    participant Gmail as GmailClient
    
    BA->>Cal: create_event(start, end, summary, description)
    Cal->>Google API: POST /calendars/{id}/events
    Google API-->>Cal: Event created
    BA->>Gmail: send(attendee_email, subject, body)
    Gmail->>Gmail SMTP: Send confirmation email
```

### Email Context Search (First Turn)
```mermaid
sequenceDiagram
    participant VS as VoiceSession
    participant Gmail as GmailClient
    participant RH as RelayHub
    
    VS->>Gmail: search([caller_name, phone], days=30)
    Gmail->>Gmail IMAP: X-GM-RAW search
    Gmail-->>VS: Recent emails
    VS->>RH: _owner_now("📧 Recent emails about...")
    RH->>Owner: WhatsApp with email context
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/tools/calendar.py` | `GoogleCalendar` service account auth |
| `backend/tools/gmail.py` | `GmailClient` IMAP/SMTP |
| `backend/pipeline/session.py` | `_first_turn_checks()` → email search |
| `backend/business/agent.py` | `_calendar_event()`, `_send_confirmation()` |

---

## Workflow 12: Call End & Data Persistence

**Trigger**: Call ends (hangup, timeout, /end, transfer)

```mermaid
flowchart TD
    End[Call Ends] --> SaveCall[Save Call Record\ncalls table]
    SaveCall --> SaveTurns[Save Call Turns\ncall_turns table]
    SaveTurns --> SaveRelay[Save Relay Messages\nrelay_messages table]
    SaveRelay --> SaveMetrics[Save Latency Metrics\ncall_metrics table]
    SaveMetrics --> SaveCost[Save Cost Breakdown\ncall_costs table]
    SaveCost --> SaveMsg[Save Messages Taken\nmessages_taken table]
    SaveMsg --> SaveAppt[Save Appointments\nappointments table]
    SaveAppt --> Retention[Retention Job\nDeletes >180 days]
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/pipeline/session.py` | `close()` → `_record_end()` |
| `backend/db/recorder.py` | `CallRecorder.record()` all event types |
| `backend/accounts/retention.py` | `run_forever()` daily cleanup |
| `backend/db/models.py` | All call-related tables |

---

## Workflow 13: Admin Data Export (DPDP)

**Trigger**: Owner requests data export

```mermaid
sequenceDiagram
    participant Owner
    participant Dashboard
    participant API as /api/account/export
    participant DB as PostgreSQL
    
    Owner->>Dashboard: Clicks "Export Data"
    Dashboard->>API: GET /api/account/export
    API->>DB: SELECT * FROM users WHERE id=?
    API->>DB: SELECT * FROM calls WHERE user_id=?
    API->>DB: SELECT * FROM call_turns WHERE user_id=?
    API->>DB: ... (all 20+ user tables)
    API->>DB: SELECT * FROM memberships WHERE business_id=?
    API-->>Dashboard: Complete JSON export
    Dashboard->>Owner: Downloads .json file
```

**Files Involved**:
| File | Role |
|---|---|
| `backend/routes/account.py` | `GET /api/account/export` |
| `backend/db/models.py` | All user-scoped tables |
| `backend/accounts/auth.py` | `require("owner")` dependency |

---

## Workflow 14: Frontend Live Call Dashboard

**Trigger**: User opens `/app/live` → clicks "Start call"

```mermaid
sequenceDiagram
    participant User
    participant LiveCall as LiveCall.jsx
    participant LCC as LiveCallClient
    participant WS as /ws/browser
    participant VS as VoiceSession
    
    User->>LiveCall: Clicks "Start call"
    LiveCall->>LCC: new LiveCallClient({phoneSim, relay})
    LCC->>WS: WS Connect + query params
    WS->>VS: VoiceSession.start()
    VS-->>WS: {"type": "ready", "call_id": "a1b2"}
    LCC->>LiveCall: onEvent(ready)
    LiveCall->>User: Shows "Listening" + orb animation
    
    loop Conversation
        User->>Mic: Speaks
        LCC->>WS: Binary PCM16 (AudioWorklet)
        WS->>VS: on_audio()
        VS-->>WS: transcript, agent_text, audio (base64)
        LCC->>LiveCall: onEvent()
        LiveCall->>User: Updates transcript, plays audio
    end
```

**Files Involved**:
| File | Role |
|---|---|
| `frontend/src/components/LiveCall.jsx` | Dashboard UI, state |
| `frontend/src/services/liveCall.js` | `LiveCallClient` WS + AudioContext |
| `frontend/public/pcm-capture-worklet.js` | AudioWorklet for mic capture |
| `backend/routes/stream.py` | `WS /ws/browser` endpoint |
| `backend/pipeline/session.py` | `VoiceSession` for browser client |

---

## Workflow Status Summary

| Workflow | Status | Notes |
|---|---|---|
| Website Load | ✅ Complete | All components functional |
| User Registration | ✅ Complete | Email OTP flow |
| Org Creation | ✅ Complete | Memberships + roles |
| Agent Config | ✅ Complete | Settings API + profile cache |
| KB Upload | ✅ Complete | Full ingestion pipeline |
| Document Indexing | ✅ Complete | Page-aware chunking + embeddings |
| Incoming Call (Personal) | ✅ Complete | Full Twilio + relay |
| RAG Question Answer | ✅ Complete | Hybrid search + grounded gen |
| Business Booking | ✅ Complete | Tool-calling + Calendar |
| WhatsApp Reply | ✅ Complete | Commands + rephrase |
| Calendar/Gmail | ✅ Complete | Service account + App Password |
| Call End + Persistence | ✅ Complete | All tables + retention |
| Data Export/Erasure | ✅ Complete | DPDP compliant |
| Live Call Dashboard | ✅ Complete | WebSocket streaming |

---

## Known Gaps in Workflows

| Workflow | Gap | Impact |
|---|---|---|
| **Exotel Calls** | Webhook + media stream not implemented | Alternative provider unsupported |
| **Call Recording** | `recording_url` column unused | No audio archive |
| **Multi-party Calls** | Not supported | Conference calls impossible |
| **SMS Fallback** | Only WhatsApp relay | No SMS for non-WhatsApp owners |
| **Analytics Dashboard** | Metrics API exists, UI minimal | Limited observability |
| **Batch KB Upload** | Single file only | No folder/zip upload |
| **KB Search UI** | Only RAG answer, no chunk browser | Limited debugging |