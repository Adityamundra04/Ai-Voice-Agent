# Complete File Reference

## Backend - Core Application

| File | Lines | Purpose | Key Exports |
|---|---|---|---|
| `backend/main.py` | 131 | FastAPI app, lifespan, router registration | `app`, `lifespan` |
| `backend/config.py` | 171 | Pydantic Settings, all env vars | `Settings`, `settings` |
| `backend/__init__.py` | 1 | Package marker | - |

## Backend - Database

| File | Lines | Purpose | Key Exports |
|---|---|---|---|
| `backend/db/__init__.py` | 1 | Package marker | - |
| `backend/db/base.py` | 50 | Async engine + session factory | `get_engine`, `get_sessionmaker`, `get_session`, `dispose_engine`, `Base` |
| `backend/db/models.py` | 290 | All SQLAlchemy ORM models (25 tables) | `User`, `AgentProfile`, `Call`, `CallTurn`, `KBDocument`, `KBChunk`, `BusinessProfile`, `Appointment`, `Contact`, `Integration`, `PhoneNumber`, `RelayMessage`, `MessageTaken`, `Booking`, `CallMetrics`, `CallCost`, `AuditLog`, `LoginCode`, `Membership`, `EmbeddingVector` |
| `backend/db/recorder.py` | ~200 | Call/event logging, default owner bootstrap | `CallRecorder`, `recorder` |
| `backend/db/migrations/versions/0001_initial_tables.py` | 271 | Core tables migration | - |
| `backend/db/migrations/versions/0002_accounts_and_business_mode.py` | 170 | Multi-user + business tables | - |
| `backend/db/migrations/versions/0003_longer_relay_channel_and_audit_actor.py` | 49 | Schema tweaks | - |
| `backend/db/migrations/versions/0004_add_rag_enhancements.py` | 83 | Vector embeddings + indexes | - |
| `backend/db/migrations/versions/0005_kb_file_path_and_status.py` | 29 | KB file tracking | - |

## Backend - Accounts (Auth & Profiles)

| File | Lines | Purpose | Key Exports |
|---|---|---|---|
| `backend/accounts/__init__.py` | 1 | Package marker | - |
| `backend/accounts/auth.py` | 106 | JWT tokens, auth dependencies | `Account`, `make_token`, `read_token`, `current_account`, `require`, `ROLES` |
| `backend/accounts/profile.py` | 162 | Profile aggregation (.env + DB) | `Profile`, `load_profile`, `invalidate`, `build_profile`, `TOOLS` |
| `backend/accounts/crypto.py` | 33 | Fernet encryption for secrets | `encrypt`, `decrypt`, `_fernet` |
| `backend/accounts/limits.py` | 24 | In-memory rate limiting | `allow`, `reset`, `_hits` |
| `backend/accounts/retention.py` | ~50 | Transcript retention job | `run_forever` |
| `backend/accounts/resolve.py` | 48 | Route WhatsApp/call to owner | `profile_for_whatsapp`, `profile_for_called_number` |

## Backend - Routes (API Endpoints)

| File | Lines | Prefix | Purpose |
|---|---|---|---|
| `backend/routes/__init__.py` | 1 | - | Package marker |
| `backend/routes/health.py` | ~20 | - | `GET /health` |
| `backend/routes/telephony.py` | 61 | - | Twilio webhook + media stream WS |
| `backend/routes/webhooks.py` | 60 | `/webhooks` | WhatsApp reply webhook |
| `backend/routes/stream.py` | 65 | - | Browser test client WS (`/ws/browser`) |
| `backend/routes/calls.py` | 105 | `/api/calls` | Call history, transcripts, metrics |
| `backend/routes/contacts.py` | ~80 | `/api/contacts` | VIP/blocked contacts CRUD |
| `backend/routes/settings_api.py` | 108 | `/api/settings` | Agent settings (name, tools, relay) |
| `backend/routes/integrations.py` | ~80 | `/api/integrations` | Google Calendar/Gmail connect |
| `backend/routes/metrics.py` | ~80 | `/api/metrics` | Latency/cost dashboards |
| `backend/routes/account.py` | 135 | `/api/account`, `/api/team` | Data export, erasure, team, audit |
| `backend/routes/business.py` | 311 | `/api/business`, `/api/appointments`, `/api/kb` | Business profile, appointments, KB |

## Backend - Services (External API Wrappers)

| File | Lines | Purpose | Key Classes |
|---|---|---|---|
| `backend/services/__init__.py` | 1 | Package marker | - |
| `backend/services/llm.py` | 130 | Groq/OpenAI-compatible LLM | `LLMProvider`, `OpenAILikeLLMProvider`, `get_llm_provider`, `get_http_client`, `close_http_client` |
| `backend/services/stt.py` | 52 | Groq Whisper STT | `STTProvider`, `GroqSTTProvider`, `get_stt_provider` |
| `backend/services/tts.py` | 183 | Edge/Google/OpenAI TTS | `TTSProvider`, `EdgeTTSProvider`, `OpenAITTSProvider`, `GoogleTTSProvider`, `get_tts_provider`, `synthesize_cached`, `mark_failed`, `backup_providers` |
| `backend/services/telephony.py` | 161 | Twilio/Exotel media bridge | `PhoneBridge`, `PROVIDERS`, `_default_session` |
| `backend/services/channels.py` | 90 | Relay channels (WhatsApp) | `RelayChannel`, `TwilioWhatsAppChannel`, `build_channels`, `send_sms` |
| `backend/services/google_auth.py` | 68 | Service account JWT auth | `signed_jwt`, `load_service_account`, `ServiceAccountAuth` |

## Backend - Services - RAG Pipeline

| File | Lines | Purpose | Key Classes |
|---|---|---|---|
| `backend/services/rag/__init__.py` | 1 | Package marker | - |
| `backend/services/rag/chunking/__init__.py` | 1 | Package marker | - |
| `backend/services/rag/chunking/base.py` | ~80 | Chunking interfaces | `ChunkingConfig`, `Chunk`, `PageMetadata`, `ChunkingStrategy`, `ChunkingResult` |
| `backend/services/rag/chunking/page_aware.py` | 283 | Page-aware chunking | `chunk_text_with_metadata`, `chunk_page`, `compute_content_hash`, `count_tokens`, `split_into_paragraphs`, `split_into_sentences`, `chunk_paragraph` |
| `backend/services/rag/chunking/pipeline.py` | 234 | Chunking pipeline | `ChunkingPipeline`, `ChunkingPipelineResult`, `chunk_text_with_metadata`, `chunk_text` |
| `backend/services/rag/embedding/__init__.py` | 1 | Package marker | - |
| `backend/services/rag/embedding/interface.py` | 97 | Embedding provider interface | `EmbeddingProvider`, `EmbeddingModelInfo`, `EmbeddingResult`, `EmbeddingProviderError`, `EmbeddingDimensionError`, `EmbeddingProviderUnavailableError` |
| `backend/services/rag/embedding/registry.py` | 166 | Provider registry | `EmbeddingModelRegistry`, `get_embedding_registry`, `get_embedding_provider` |
| `backend/services/rag/embedding/providers/sentence_transformers.py` | 187 | all-MiniLM-L6-v2 provider | `SentenceTransformersProvider`, `create_sentence_transformers_provider` |
| `backend/services/rag/embedding/pipeline.py` | 425 | Ingestion pipeline | `EmbeddingPipeline`, `IngestionResult`, `ChunkWithEmbedding`, `ingest_document` |
| `backend/services/rag/retrieval.py` | 354 | Hybrid retrieval | `RetrievalStrategy`, `RetrievalConfig`, `RetrievalResult`, `HybridRetriever`, `hybrid_search` |
| `backend/services/rag/generation.py` | 434 | Grounded answer generation | `AbstentionReason`, `Citation`, `GroundedAnswer`, `AnswerConfig`, `ContextBuilder`, `GroundedAnswerGenerator`, `generate_grounded_answer` |

## Backend - Pipeline (Real-time Voice)

| File | Lines | Purpose | Key Classes |
|---|---|---|---|
| `backend/pipeline/__init__.py` | 1 | Package marker | - |
| `backend/pipeline/session.py` | 708 | VoiceSession core logic | `VoiceSession`, `Send` |
| `backend/pipeline/prompts.py` | 194 | System prompts + fixed phrases | `build_system_prompt`, `get_system_prompt`, `greeting`, `waiting_line`, `take_message_line`, `repeat_line`, `ack_line`, `goodbye_line`, `owner_reply_prompt`, `owner_reply_user_message`, `relay_verbatim`, `looks_like_relay`, `vip_greeting`, `blocked_line`, `transfer_line`, `time_up_line`, `SPAM_CHECK_PROMPT` |
| `backend/pipeline/relay.py` | 136 | RelayHub (owner ↔ caller) | `RelayHub`, `HELP`, `relay_hub`, `free_text` |
| `backend/pipeline/understanding.py` | 50 | Name/email/phone extraction | `extract_name`, `extract_email`, `normalize_phone`, `_NAME_PATTERNS`, `_NOT_NAMES`, `_EMAIL` |
| `backend/pipeline/audio.py` | 81 | Audio utilities | `SAMPLE_RATE`, `pcm16_to_float`, `float_to_pcm16`, `resample`, `pcm16_to_wav`, `simulate_phone_line`, `mulaw_decode`, `mulaw_encode`, `decode_to_pcm16` |
| `backend/pipeline/vad.py` | ~150 | Voice Activity Detection | `SileroVAD`, `VADSegmenter`, `EnergyVAD` |
| `backend/pipeline/text.py` | ~80 | Text utilities | `SentenceSplitter`, `clean_for_tts`, `is_probably_noise` |
| `backend/pipeline/commands.py` | ~80 | Owner slash commands | `parse_command`, `handle_command` |
| `backend/pipeline/models/` | - | ONNX model files | `silero_vad.onnx` |

## Backend - Business Logic

| File | Lines | Purpose | Key Classes |
|---|---|---|---|
| `backend/business/__init__.py` | 1 | Package marker | - |
| `backend/business/agent.py` | 379 | BusinessAgent (tool-calling) | `BusinessAgent`, `parse_action`, `MAX_TOOL_STEPS`, `ACTION` |
| `backend/business/kb.py` | 364 | KB CRUD + hybrid search | `KBError`, `extract_text`, `chunk`, `hybrid_search`, `add_document`, `add_document_enhanced`, `list_documents`, `get_document_chunks`, `reprocess_document`, `delete_document`, `invalidate` |
| `backend/business/bm25.py` | 81 | BM25 keyword search | `BM25`, `tokens`, `search`, `invalidate`, `_index`, `_load` |
| `backend/business/rag_tool.py` | 122 | RAG wrapper for voice | `RAGTool`, `rag_answer` |
| `backend/business/prompts.py` | 93 | Business system prompt | `build_business_prompt`, `business_greeting`, `followup_text`, `hours_text`, `TOOLS_HELP` |
| `backend/business/slots.py` | ~150 | Appointment slot logic | `Service`, `services`, `find_service`, `free_starts`, `book`, `booked_on`, `BookingError`, `fmt_time`, `fmt_day`, `fmt_slots`, `fmt_starts`, `spoken_when` |

## Backend - Tools (Integrations)

| File | Lines | Purpose | Key Classes |
|---|---|---|---|
| `backend/tools/__init__.py` | 1 | Package marker | - |
| `backend/tools/calendar.py` | 103 | Google Calendar | `GoogleCalendar`, `CalendarError`, `get_calendar`, `calendar_for`, `service_account_email` |
| `backend/tools/gmail.py` | 111 | Gmail IMAP/SMTP | `GmailClient`, `get_gmail`, `gmail_for`, `format_results` |
| `backend/tools/contacts.py` | ~50 | Contact lookup | `lookup` |
| `backend/tools/scheduling.py` | 164 | Hindi/English parsing | `tz`, `now`, `parse_hours`, `working_hours`, `working_days`, `find_day`, `find_time`, `parse_booking`, `booking_problem`, `free_slots`, `fmt_time`, `fmt_day`, `fmt_slots`, `spoken_when` |
| `backend/tools/check_setup.py` | ~50 | Config validation | `check_setup` |
| `backend/tools/phone_urls.py` | ~30 | Generate Twilio URLs | `generate_urls` |

## Backend - Metrics

| File | Lines | Purpose | Key Classes |
|---|---|---|---|
| `backend/metrics/__init__.py` | 1 | Package marker | - |
| `backend/metrics/timing.py` | ~60 | Latency tracking | `StageTimer` |
| `backend/metrics/cost.py` | ~60 | Cost calculation | `CallUsage`, `call_cost_inr` |

---

## Frontend - Core

| File | Lines | Purpose |
|---|---|---|
| `frontend/package.json` | 30 | Dependencies + scripts |
| `frontend/tsconfig.json` | ~30 | TypeScript config |
| `frontend/tsconfig.node.json` | ~10 | Node TS config |
| `frontend/vite.config.ts` | ~30 | Vite config |
| `frontend/index.html` | ~20 | Entry HTML |
| `frontend/src/main.jsx` | 10 | React bootstrap |
| `frontend/src/Root.jsx` | 56 | Routes + AuthProvider |
| `frontend/src/App.jsx` | 314 | Push-to-talk dashboard |
| `frontend/src/design-tokens.ts` | 149 | Design system (colors, spacing, typography) |
| `frontend/src/index.css` | ~300 | Global styles + CSS variables |
| `frontend/src/animation-utils.ts` | ~80 | Framer Motion / GSAP helpers |

## Frontend - Context

| File | Lines | Purpose |
|---|---|---|
| `frontend/src/context/AuthContext.jsx` | 388 | JWT auth, org switching, WS tickets |

## Frontend - Services

| File | Lines | Purpose |
|---|---|---|
| `frontend/src/services/voiceApi.js` | 48 | Legacy REST `/api/voice/process` |
| `frontend/src/services/liveCall.js` | 126 | `LiveCallClient` WebSocket streaming |

## Frontend - Components

| File | Lines | Purpose |
|---|---|---|
| `frontend/src/components/StartPage.tsx` | ~200 | Landing page |
| `frontend/src/components/ProjectInquiry.tsx` | ~150 | Contact form |
| `frontend/src/components/KnowledgeBase.tsx` | 467 | KB management + RAG testing |
| `frontend/src/components/LiveCall.jsx` | 394 | Live call dashboard (WS) |
| `frontend/src/components/Login.tsx` | ~150 | Email OTP / Admin login |
| `frontend/src/components/Hero.tsx` | ~100 | Hero section |
| `frontend/src/components/Hero3D.tsx` | ~200 | Three.js 3D hero |
| `frontend/src/components/VoiceVisualizer.jsx` | ~100 | Orb animation |
| `frontend/src/components/MicrophoneButton.jsx` | ~80 | Push-to-talk button |
| `frontend/src/components/Transcript.jsx` | ~80 | Live transcript display |
| `frontend/src/components/ChatHistory.jsx` | ~80 | Conversation history |
| `frontend/src/components/Stats.tsx` | ~80 | Metrics display |
| `frontend/src/components/DocumentList.tsx` | ~80 | KB document list |
| `frontend/src/components/DetailDialog.tsx` | ~80 | Document detail modal |
| `frontend/src/components/DetailContent.tsx` | ~80 | Document detail content |
| `frontend/src/components/Showcase.tsx` | ~80 | Feature showcase |
| `frontend/src/components/Services.tsx` | ~80 | Services grid |
| `frontend/src/components/ScrollStory.tsx` | ~100 | Scroll animation |
| `frontend/src/components/ScrollStoryCanvas.tsx` | ~100 | Three.js scroll canvas |
| `frontend/src/components/CTA.tsx` | ~50 | Call to action |
| `frontend/src/components/Footer.tsx` | ~50 | Footer |
| `frontend/src/components/Preloader.tsx` | ~50 | Loading screen |

## Frontend - Public Assets

| File | Purpose |
|---|---|
| `frontend/public/favicon.svg` | Favicon |
| `frontend/public/pcm-capture-worklet.js` | AudioWorklet for mic capture |

---

## Configuration & Deployment

| File | Purpose |
|---|---|
| `docker-compose.yml` | Local dev stack (PostgreSQL + optional backend) |
| `docker-compose.prod.yml` | Production stack (Caddy + backend + db) |
| `Dockerfile` | Backend container image |
| `deploy/web.Dockerfile` | Frontend production build (nginx) |
| `deploy/Caddyfile` | Reverse proxy config |
| `alembic.ini` | Alembic migration config |
| `pyproject.toml` | Python project config (pytest, ruff) |
| `requirements.txt` | Python dependencies |
| `requirements-dev.txt` | Dev dependencies |
| `package.json` | Root npm scripts |
| `package-lock.json` | npm lockfile |
| `.env.example` | Environment template (165 lines) |
| `.env` | Local environment (gitignored) |
| `.gitignore` | Git ignore rules |
| `.dockerignore` | Docker ignore rules |
| `README.md` | Project documentation |

---

## Data & Storage

| Path | Purpose |
|---|---|
| `kb_uploads/` | Uploaded KB PDFs (local storage) |
| `storage/orgs/{org_id}/kbs/{kb_id}/` | Per-org KB storage (legacy) |
| `data/menu.json` | Legacy website data |
| `data/orders.json` | Legacy website data |
| `service-account.json` | Google service account key (gitignored) |
| `test_fk.db` | Test SQLite database |

---

## Evaluation & Tests

| Path | Purpose |
|---|---|
| `eval/__init__.py` | Package marker |
| `eval/harness.py` | E2E latency measurement |
| `eval/latency_report.py` | Statistical analysis |
| `tests/conftest.py` | Pytest fixtures |
| `tests/fakes.py` | Fake implementations |
| `tests/platform.py` | Platform helpers |
| `tests/test_*.py` | ~30 test files (unit, integration, e2e) |

---

## Legacy / Unused Files

| File | Status | Notes |
|---|---|---|
| `original.css` | ❌ Unused | Legacy styling |
| `data/menu.json` | ❌ Unused | Legacy website data |
| `data/orders.json` | ❌ Unused | Legacy website data |
| `README.md` | ⚠️ Outdated | References old `server.js` |
| `eval/latency_report.py` | ⚠️ Standalone | Not integrated with tests |
| `deploy/web.Dockerfile` | ⚠️ Not used | Not in docker-compose |
| `backend/tools/phone_urls.py` | ⚠️ Utility | Generate Twilio URLs only |

---

## File Statistics

| Category | Files | Est. Lines |
|---|---|---|
| Backend Python | 85 | ~12,000 |
| Frontend TypeScript/JSX | 30 | ~5,000 |
| Configuration | 15 | ~500 |
| Tests | 30 | ~5,000 |
| Migrations | 5 | ~600 |
| **Total** | **~165** | **~23,000** |