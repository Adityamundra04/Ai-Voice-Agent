# 20-Minute Project Presentation Script
## AI Voice Agent - Multi-tenant SaaS Platform

---

## Team Roles & Speaking Order

| Presenter | Role | Focus Area | Time |
|---|---|---|---|
| **Person A** | Frontend Lead | Frontend Architecture, UI/UX, Three.js, WebSocket Client | 5 min |
| **Person B** | Database Engineer | PostgreSQL Schema, pgvector, Migrations, Tenant Isolation | 4 min |
| **Person C** | Backend Lead | FastAPI, Voice Pipeline, Telephony, Relay, Business Logic | 6 min |
| **Person D** | AI/ML Engineer | RAG Pipeline, LLM/STT/TTS, Grounded Generation, Hybrid Search | 5 min |

---

## ⏱️ TIMING BREAKDOWN

| Segment | Duration | Presenter |
|---|---|---|
| **Opening & Demo** | 2:00 | Person A |
| **Frontend Deep Dive** | 3:00 | Person A |
| **Database Architecture** | 4:00 | Person B |
| **Backend & Voice Pipeline** | 6:00 | Person C |
| **AI/ML & RAG** | 5:00 | Person D |

**Total: 20:00** (includes 30-sec buffer for transitions)

---

## 🎬 SCRIPT

---

### [0:00 – 2:00] OPENING & LIVE DEMO
**Presenter: Person A (Frontend Lead)**

> **[Slide 1: Title]**
> "Good [morning/afternoon]. I'm [Name], Frontend Lead. With me are [Person B] on Database, [Person C] on Backend, and [Person D] on AI/ML.
>
> We're presenting **AI Voice Agent** — a multi-tenant SaaS platform that acts as an AI receptionist for Indian businesses. It answers phone calls 24/7 in Hindi and English, retrieves answers from uploaded documents, books appointments via Google Calendar, and escalates to the owner on WhatsApp when needed.
>
> **[Slide 2: Live Demo - 60 seconds]**
> Let me show you the live call dashboard."
>
> **[LIVE DEMO - 60 seconds]**
> 1. Open `http://localhost:5173/app/live`
> 2. Click "Start call" → Speak: *"Hello, I want to book a consultation for tomorrow 4pm"*
> 3. Show real-time transcript, orb animation, latency metrics
> 4. Click "End call"
> 5. Quick switch to `/app/kb` → Show document upload + RAG answer with citations
>
> **[Slide 3: Key Metrics]**
> - **End-to-end latency**: ~600-800ms (STT 150ms + LLM 300ms + TTS 200ms)
> - **Languages**: Hindi (Devanagari) + English with auto-detection per turn
> - **Tenants**: Full multi-tenant with DPDP compliance (180-day auto-delete, export/erasure)
> - **Integrations**: Twilio Voice/WhatsApp, Groq LLM/STT, Edge TTS, Google Calendar, Gmail

---

### [2:00 – 5:00] FRONTEND ARCHITECTURE
**Presenter: Person A (Frontend Lead)**

> **[Slide 4: Frontend Stack]**
> React 18 + TypeScript + Vite. Three key design decisions:
>
> **1. Two Voice Interfaces**
> - **Push-to-Talk** (`/app/ptt`) — REST-based, single-turn, good for testing
> - **Live Call** (`/app/live`) — WebSocket streaming, production-grade
>
> **2. Real-time WebSocket Client** (`services/liveCall.js`)
> ```javascript
> // AudioWorklet captures 16kHz PCM16 from microphone
> // Streams binary frames to /ws/browser
> // Plays MP3 base64 chunks via AudioContext.decodeAudioData
> // Handles barge-in: generation++ clears playback queue instantly
> ```
>
> **3. Three.js 3D Visualizations** (Landing page + Voice Visualizer)
> - Hero3D: Floating orbs with mouse parallax (60fps on mobile)
> - VoiceVisualizer: Orb state machine (idle → listening → thinking → speaking → waiting_owner)
>
> **[Slide 5: State Management & Auth]**
> - **No Redux** — React Context + hooks (AuthContext.jsx: 388 lines)
> - JWT with auto-refresh 5min before expiry
> - Organization switching with token rotation
> - WebSocket ticket generation for LiveCall auth
>
> **[Slide 6: Knowledge Base UI]**
> - Drag-drop upload with XHR progress (not fetch — needed for progress events)
> - RAG testing panel: query → hybrid_rrf/bm25_only/vector_only → answer + citations + confidence
> - Document list with status badges, reprocess/delete actions

---

### [5:00 – 9:00] DATABASE ARCHITECTURE
**Presenter: Person B (Database Engineer)**

> **[Slide 7: PostgreSQL + pgvector]**
> PostgreSQL 16 with **pgvector extension** for 384-dim embeddings. No separate vector DB needed.
>
> **[Slide 8: 25 Tables - Core Groups]**
> ```
> USERS & AUTH (5 tables)
> ├── users, agent_profiles, phone_numbers, contacts, integrations
> │
> CALLS & METRICS (7 tables)
> ├── calls, call_turns, relay_messages, messages_taken
> ├── call_metrics, call_costs, bookings (legacy)
> │
> BUSINESS & KB (5 tables)
> ├── business_profiles, appointments
> ├── kb_documents, kb_chunks (with embedding vector(384))
> │
> AUTH & AUDIT (3 tables)
> ├── login_codes, memberships, audit_log
> ```
>
> **[Slide 9: Critical Indexes & Constraints]**
> - **pgvector IVFFLAT** on `kb_chunks.embedding` (cosine similarity)
> - **Unique constraint**: `kb_documents (user_id, content_hash)` — prevents duplicate uploads
> - **Tenant isolation**: Every table has `user_id` + composite indexes
> - **Cascade deletes**: User deletion → all 20+ related tables cleaned
>
> **[Slide 10: Migration History (5 versions)]**
> | Version | Tables Added |
> |---|---|
> | 0001 | Core: users, calls, contacts, integrations, phone_numbers, audit_log |
> | 0002 | Multi-user: login_codes, memberships, business_profiles, kb_documents, kb_chunks, appointments |
> | 0003 | Schema tweaks: audit_log.actor(255), relay_messages.channel(40) |
> | 0004 | **RAG**: kb_chunks.embedding vector(384), page_number, content_hash, **HNSW index (commented!)** |
> | 0005 | KB tracking: file_path, status |
>
> **[Slide 11: Tenant Isolation Enforcement]**
> ```python
> # Every query auto-filters by user_id via current_account dependency
> query = select(Call).where(Call.user_id == account.user_id)
> # RAG retrieval:
> .where(KBChunk.user_id == self.user_id)  # services/rag/retrieval.py:170
> # Profile resolution routes WhatsApp/calls to correct owner
> profile_for_whatsapp(sender) → matches User.whatsapp_number
> profile_for_called_number(called) → matches PhoneNumber.number
> ```

---

### [9:00 – 15:00] BACKEND & VOICE PIPELINE
**Presenter: Person C (Backend Lead)**

> **[Slide 12: FastAPI Architecture]**
> Layered: **Routers → Services → Pipeline → SQLAlchemy → PostgreSQL**
> - **13 Routers** registered in `main.py` (health, telephony, webhooks, stream, calls, contacts, settings, integrations, metrics, account, business)
> - **Dependency Injection**: `current_account` (JWT), `get_session` (AsyncSession), `require(role)` (RBAC)
> - **CORS**: All localhost ports + FRONTEND_URL
> - **Lifespan**: DB engine → Recorder bootstrap → Retention task → Cleanup

> **[Slide 13: Voice Pipeline — The Heart (session.py: 708 lines)]**
> ```
> VoiceSession State Machine:
> SCREENING → WAITING_OWNER → SPEAKING_REPLY → WAITING_CALLER → ENDED
>        (relay mode)                    (business mode: ASSISTANT)
> ```
> **Key Flow per Turn:**
> 1. **Twilio Media Stream** → `PhoneBridge._to_pipeline()` → 8kHz μ-law → 16kHz float32
> 2. **VAD** (Silero ONNX + energy fallback) → SpeechEnd event
> 3. **STT** (Groq Whisper large-v3-turbo) → transcript + language detect (Devanagari = Hindi)
> 4. **BRANCH**:
>    - **Personal/Relay**: RelayHub → WhatsApp → Owner reply → LLM rephrase → TTS
>    - **Business**: RAG search → Grounded LLM → TTS **OR** Tool-calling (book/transfer/message)
> 5. **Barge-in**: VAD detects speech during TTS → `clear` to Twilio → cancel current TTS

> **[Slide 14: Twilio Integration (routes/telephony.py + services/telephony.py)]**
> - **Incoming Webhook** (`/telephony/twilio/incoming`): Validates `X-Twilio-Signature` (HMAC-SHA1), returns TwiML with `<Stream>`
> - **Media Stream WS** (`/ws/telephony/twilio/{token}`): HMAC token auth, `PhoneBridge` handles μ-law↔PCM16 conversion
> - **Outbound Audio**: MP3 → miniaudio → PCM16 8kHz → μ-law → base64 chunks + mark events for playback tracking
> - **Transfer**: Twilio `<Dial>` via REST API (warm transfer not yet implemented)

> **[Slide 15: WhatsApp Relay (pipeline/relay.py + routes/webhooks.py)]**
> - **Owner → Caller**: Owner types in WhatsApp → Webhook (`/webhooks/twilio-whatsapp`) → `RelayHub.handle_owner_message()` → `VoiceSession.on_owner_message()` → LLM rephrase (if `RELAY_REPHRASE=true`) → TTS
> - **Commands**: `/book kal 4pm`, `/msg`, `/end`, `/transfer`, `/help`
> - **Spam Check**: First turn → LLM: "SPAM or OK" → Warning to owner
> - **VIP Auto-transfer**: `VIP_AUTO_TRANSFER=true` + `OWNER_PHONE` set → direct `<Dial>`

> **[Slide 16: Business Mode & Tool-Calling (business/agent.py)]**
> - **BusinessAgent** replaces relay with tool-calling receptionist
> - **Tools**: `check_slots`, `book`, `handoff`, `take_message`, `end_call`
> - **ACTION Protocol**: LLM outputs `ACTION {"tool": "book", "day": "tomorrow", "time": "4pm"...}` → Parsed → Executed → `TOOL RESULT` fed back
> - **RAG First**: If query not action-oriented → `rag_answer()` → Grounded answer → Skip tools
> - **Calendar**: Google Calendar service account → free/busy + event creation
> - **Gmail**: App Password → IMAP search (caller context) + SMTP send (confirmations)

> **[Slide 17: Observability & Costs]**
> - **StageTimer**: p50/p95 for STT, LLM TTFT, TTS, First Audio
> - **CallCost**: STT ₹0.01/sec + LLM ₹0.008/token + TTS ₹0.0001/char + Twilio ₹1/min + WhatsApp ₹0.50/msg
> - **Retention Job**: Daily 03:00 UTC → deletes transcripts >180 days (DPDP)

---

### [15:00 – 20:00] AI/ML & RAG PIPELINE
**Presenter: Person D (AI/ML Engineer)**

> **[Slide 18: Model Stack]**
> | Component | Provider | Model | Key Config |
> |---|---|---|---|
> | **STT** | Groq | whisper-large-v3-turbo | Auto language detect |
> | **LLM** | Groq | openai/gpt-oss-20b | temp=0.4, max_tokens=400, reasoning_effort=low |
> | **TTS (Primary)** | Microsoft Edge | hi-IN-SwaraNeural / en-IN-NeerjaNeural | Free, cached phrases |
> | **TTS (Fallback)** | Google Cloud | hi-IN-Wavenet-A / en-IN-Wavenet-A | 4M chars/mo free |
> | **Embeddings** | sentence-transformers | all-MiniLM-L6-v2 (384-dim) | Batch=32, normalized |

> **[Slide 19: RAG Ingestion Pipeline (services/rag/embedding/pipeline.py)]**
> ```
> Upload PDF → Validate (≤10MB) → Save to kb_uploads/
>         ↓
> Extract text (pypdf) → Page metadata preserved
>         ↓
> Page-aware chunking (800 chars, 100 overlap, paragraph/sentence boundaries)
>         ↓
> SHA-256 content hash (document + chunk level deduplication)
>         ↓
> Batch embed (all-MiniLM-L6-v2, 384-dim, batch=32, normalized)
>         ↓
> Store: kb_documents + kb_chunks (embedding vector(384))
>         ↓
> Invalidate BM25 cache → Document ready
> ```

> **[Slide 20: Hybrid Retrieval (services/rag/retrieval.py)]**
> ```
> Query → BM25 Search (keyword, cached 10min per user) → Top 20
>    ↓
> Query → Embed → Vector Search (cosine similarity in Python, O(n)) → Top 20
>    ↓
> RRF Fusion (k=10): score = Σ(1/(k + rank)) → Top 8 fused
>    ↓
> Filter score ≥ 0.001
>    ↓
> Build context: [Source 1] pricing.pdf (p.1): "Consultation: ₹500 (30 min)"
>    ↓
> LLM Generation with strict citation prompt
>    ↓
> Parse [Source N] citations → Map to claims → Confidence = avg(citation scores)
>    ↓
> Return: Answer + Citations + Confidence + Abstention reason
> ```
>
> **Why RRF over weighted sum?** Rank-based fusion is more robust to score scale differences between BM25 and cosine similarity.

> **[Slide 21: Grounded Generation with Abstention (services/rag/generation.py)]**
> ```python
> # Abstention thresholds (configurable in AnswerConfig)
> min_relevance_score = 0.001      # Filter retrieved chunks
> confidence_threshold = 0.02      # If max_score < this → ABSTAIN
> 
> # Abstention reasons:
> NO_RESULTS          → "I don't have any information in uploaded documents..."
> LOW_CONFIDENCE      → "Available information doesn't seem relevant enough..."
> IRRELEVANT_RESULTS  → "Couldn't extract relevant information..."
> ```
> **Citation Mapping**: Regex extracts `[Source N]` → maps to claim sentences → returns structured citations with `document_filename`, `page_number`, `evidence_text`, `score`

> **[Slide 22: Voice Agent Integration]**
> **Personal Mode** (`pipeline/session.py:322`):
> ```python
> results = await kb.hybrid_search(user_id, query, k=4)
> if relevant: rag_context = "Context from KB: ..."; await _speak_llm(messages + rag_context)
> ```
>
> **Business Mode** (`business/agent.py:79`):
> ```python
> rag_result = await rag_answer(user_id, query, strategy="hybrid_rrf", top_k=6)
> if not rag_result["should_abstain"]:
>     await self.s._speak_fixed(rag_result["answer"])  # Direct TTS, no tools
> else:
>     # Notify owner via WhatsApp, ask caller to repeat
> ```
>
> **Key Insight**: Business mode tries RAG **first** for knowledge questions. Only falls back to tool-calling for actions (booking, transfer). This avoids unnecessary WhatsApp relay for FAQ questions.

> **[Slide 23: Current Limitations & Next Steps]**
> | Limitation | Impact | Fix |
> |---|---|---|
> | **No HNSW index** | Vector search O(n) in Python | Enable HNSW in migration 0004 |
> | **BM25 cache TTL only** | Stale results after upload | Auto-invalidate on upload |
> | **Single embedding model** | Limited multilingual support | Add multilingual-e5 or IndicBERT |
> | **No query expansion** | Hindi/English synonyms missed | Add LLM-based query rewriting |
> | **Citation mapping heuristic** | Regex-based, may miss citations | Structured output (JSON mode) |

---

## 🎯 CLOSING (Last 30 seconds)
**All Presenters Together**

> **[Slide 24: Summary & Ask]**
>
> **Person A**: "Frontend delivers real-time voice UX with WebSocket streaming, 3D visualizations, and a complete KB management dashboard."
>
> **Person B**: "Database uses PostgreSQL + pgvector for unified relational + vector storage, with strict tenant isolation across 25 tables and 5 migrations."
>
> **Person C**: "Backend orchestrates the entire voice pipeline — Twilio media streams, VAD, STT/LLM/TTS streaming, WhatsApp relay, and business tool-calling — all in a layered FastAPI architecture."
>
> **Person D**: "AI stack uses Groq for STT/LLM, Edge/Google TTS, and sentence-transformers embeddings. RAG uses hybrid BM25+Vector with RRF fusion and grounded generation with citations and abstention."
>
> **Together**: "We're production-ready on features. Next sprint: HNSW index, rate limiting, structured logging, and splitting the VoiceSession monolith. Questions?"

---

## 📋 PRESENTER NOTES & TIPS

### Transition Phrases
| From → To | Phrase |
|---|---|
| Demo → Frontend | "Let me walk you through how we built that real-time experience..." |
| Frontend → Database | "The frontend talks to a PostgreSQL backend with pgvector — [Person B] will explain the schema." |
| Database → Backend | "The database powers a voice pipeline that handles thousands of concurrent streams — [Person C]." |
| Backend → AI/ML | "All that orchestration sits on top of our AI stack — [Person D] will show the RAG magic." |
| AI/ML → Closing | "That's the full stack. Let's summarize." |

### Demo Backup Plan
If live demo fails:
1. Show pre-recorded 30-sec video (have ready)
2. Walk through screenshots in slides
3. Explain the latency metrics from `call_metrics` table

### Time Management
- **Green light** (on track): Continue normally
- **Yellow light** (30s over): Skip code snippets, focus on architecture
- **Red light** (1min over): Jump to next section, cut details

### Q&A Prep (Common Questions)
| Question | Owner | Answer Pointer |
|---|---|---|
| "How do you handle Hindi + English mixing?" | Person D | Devanagari detection per turn → TTS voice selection |
| "Why not Pinecone/Weaviate?" | Person B | pgvector keeps stack simple, no extra infra, tenant isolation built-in |
| "What's the max concurrent calls?" | Person C | Limited by Groq rate limits + Twilio channels; horizontal scaling via multiple backend replicas |
| "How accurate is RAG?" | Person D | Depends on chunk quality; grounded generation prevents hallucination; abstention catches low-confidence |
| "Can I use my own TTS?" | Person C | Yes — TTSProvider interface, add new class in `services/tts.py` |

---

## 📎 SLIDE DECK OUTLINE (15 Slides)

| # | Title | Presenter |
|---|---|---|
| 1 | Title / Team | All |
| 2 | Live Demo | Person A |
| 3 | Key Metrics | Person A |
| 4 | Frontend Stack | Person A |
| 5 | State & Auth | Person A |
| 6 | KB UI | Person A |
| 7 | PostgreSQL + pgvector | Person B |
| 8 | 25 Tables Overview | Person B |
| 9 | Indexes & Constraints | Person B |
| 10 | Migration History | Person B |
| 11 | Tenant Isolation | Person B |
| 12 | FastAPI Architecture | Person C |
| 13 | Voice Pipeline State Machine | Person C |
| 14 | Twilio Integration | Person C |
| 15 | WhatsApp Relay | Person C |
| 16 | Business Mode & Tool-Calling | Person C |
| 17 | Observability | Person C |
| 18 | Model Stack | Person D |
| 19 | RAG Ingestion | Person D |
| 20 | Hybrid Retrieval (RRF) | Person D |
| 21 | Grounded Generation + Abstention | Person D |
| 22 | Voice Agent Integration | Person D |
| 23 | Limitations & Roadmap | Person D |
| 24 | Summary & Ask | All |

---

**Total Slides: 24** (≈ 50 sec/slide average)

---

*End of Script — Good luck team!* 🚀