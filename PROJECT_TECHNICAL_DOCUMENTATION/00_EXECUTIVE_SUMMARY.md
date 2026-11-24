# Executive Summary

## Project Overview

**AI Voice Agent** is a multi-tenant SaaS platform that provides an AI-powered voice call agent for businesses and individuals. The system answers incoming phone calls, conducts natural conversations in Hindi and English, retrieves answers from a knowledge base (RAG), and can relay calls to the owner via WhatsApp for human intervention.

## What It Does

1. **Answers Phone Calls**: Receives incoming calls via Twilio, streams audio in real-time
2. **Speech Recognition**: Uses Groq Whisper (whisper-large-v3-turbo) for STT with Hindi/English auto-detection
3. **Conversational AI**: Uses Groq LLM (openai/gpt-oss-20b) with streaming responses
4. **Text-to-Speech**: Microsoft Edge TTS (free) with Google WaveNet fallback
5. **Knowledge Base (RAG)**: Upload PDF/TXT/MD/CSV documents → automatic chunking, embedding (sentence-transformers/all-MiniLM-L6-v2), hybrid BM25+vector retrieval
6. **WhatsApp Relay**: Forwards caller messages to owner's WhatsApp; speaks owner's typed replies back to caller
7. **Business Mode**: Appointment booking, calendar integration, FAQ answering, staff handoff
8. **Multi-tenant**: Users, organizations, roles (owner/admin/staff), tenant-isolated data

## Technology Stack

| Layer | Technology |
|-------|------------|
| **Backend** | FastAPI 0.115, Python 3.10+, SQLAlchemy 2.0 (async), Alembic |
| **Frontend** | React 18, Vite, TypeScript, React Router v7, Three.js (@react-three/fiber) |
| **Database** | PostgreSQL 16 with pgvector (384-dim embeddings) |
| **LLM/STT** | Groq API (Whisper large-v3-turbo, GPT-OSS 20B) |
| **TTS** | Edge TTS (primary), Google Cloud TTS (fallback), OpenAI TTS (optional) |
| **VAD** | Silero VAD (ONNX) via onnxruntime |
| **Telephony** | Twilio Media Streams (8 kHz μ-law) |
| **WhatsApp** | Twilio WhatsApp Sandbox / Business API |
| **Calendar** | Google Calendar API (service account) |
| **Email** | Gmail IMAP/SMTP (App Password) |
| **Embeddings** | sentence-transformers/all-MiniLM-L6-v2 (384-dim) |
| **Auth** | HMAC-signed JWT tokens (no OAuth provider) |
| **Deployment** | Docker Compose, Caddy reverse proxy |

## Key Architectural Decisions

1. **Streaming-First Voice Pipeline**: WebSocket media streams from Twilio → VAD segmentation → STT → LLM streaming → TTS streaming → audio back to caller. End-to-end latency ~500-800ms.
2. **Hybrid RAG**: BM25 (keyword) + vector (semantic) with Reciprocal Rank Fusion (RRF). No external vector DB—uses pgvector in PostgreSQL.
3. **Multi-tenant by Default**: Every database row has `user_id`; all queries filtered by it. Single-tenant `.env` owner works without database.
4. **Relay Architecture**: Owner replies via WhatsApp webhook → relay hub → active call session → TTS → caller. Commands: `/book`, `/msg`, `/end`, `/transfer`, `/help`.
5. **No External Vector DB**: Embeddings stored in `kb_chunks.embedding` (pgvector vector(384)). Cosine similarity computed in Python (no HNSW index yet).
6. **Cached Fixed Phrases**: Greetings, waiting lines, goodbyes synthesized once and reused—zero TTS cost/latency after first call.

## Current Status

| Component | Status |
|-----------|--------|
| Core voice pipeline (STT→LLM→TTS) | ✅ Complete |
| Twilio telephony integration | ✅ Complete |
| WhatsApp relay (Twilio sandbox) | ✅ Complete |
| RAG ingestion (PDF/TXT/MD/CSV) | ✅ Complete |
| Hybrid BM25+vector retrieval | ✅ Complete |
| Grounded answer generation with citations | ✅ Complete |
| Business mode (appointments, FAQ, handoff) | ✅ Complete |
| Google Calendar integration | ✅ Complete |
| Gmail integration (search + send) | ✅ Complete |
| Multi-tenant SaaS (users, orgs, roles) | ✅ Complete |
| Frontend dashboards (live call, push-to-talk, KB) | ✅ Complete |
| Admin dashboard (settings, team, audit, data export) | ✅ Complete |
| Production Docker/Caddy setup | ✅ Complete |
| Automated transcript retention (DPDP) | ✅ Complete |
| Comprehensive test suite | ✅ Complete |

## Running the Project

```powershell
# 1. Start PostgreSQL with pgvector
docker compose up -d db

# 2. Run migrations
cd backend && alembic upgrade head

# 3. Configure .env (copy .env.example to .env and fill in keys)
# Required: GROQ_API_KEY, SECRET_KEY, TWILIO credentials for phone/WhatsApp

# 4. Start backend
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# 5. Start frontend (in another terminal)
cd frontend && npm install && npm run dev
```

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Documentation Structure

This documentation package contains 20 detailed technical documents covering every aspect of the system. See `MASTER_INDEX.md` for the complete table of contents.