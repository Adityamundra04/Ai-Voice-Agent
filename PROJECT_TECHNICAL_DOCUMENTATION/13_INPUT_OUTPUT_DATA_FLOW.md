# Input/Output Data Flow Analysis

## Module-Level I/O Mapping

| Module | Input | Processing | Output |
|---|---|---|---|
| **Frontend (App.jsx)** | Microphone audio (MediaRecorder) | Record → POST `/api/voice/process` | Transcript, Response, Audio (base64) |
| **Frontend (LiveCall.jsx)** | Mic stream (AudioWorklet) | WS `/ws/browser` → binary PCM16 | Real-time audio playback, transcript, metrics |
| **Twilio Webhook** | `From`, `To`, `CallSid` (form) | Validate sig → TwiML with Stream URL | TwiML XML |
| **Media Stream WS** | Base64 μ-law audio frames | Decode → resample 8k→16k → pipeline | Agent audio (μ-law), marks, clear |
| **VoiceSession** | 16kHz float32 audio | VAD → STT → LLM → TTS | Transcript, Agent text, MP3 audio, Metrics |
| **VAD** | 16kHz float32 chunks | Silero ONNX inference | Speech probability → Segment events |
| **STT (Groq)** | Audio bytes (WAV/WEBM) | Whisper inference | Text transcript |
| **LLM (Groq)** | Messages (system + history) | GPT-OSS inference (streaming) | Text deltas → Full response |
| **TTS (Edge/Google)** | Text + voice | Neural synthesis | MP3 audio bytes |
| **RAG Ingestion** | File bytes + filename | Extract → Chunk → Embed → Store | Document record + Chunks + Embeddings |
| **RAG Retrieval** | Query text | BM25 + Vector → RRF → Context | Ranked chunks with scores |
| **RAG Generation** | Query + Context | LLM with citation prompt | Answer + Citations + Confidence |
| **WhatsApp Webhook** | `From`, `Body` (form) | Validate sig → Route to call | Empty TwiML |
| **Calendar** | start, end, summary | Google Calendar API | Event ID |
| **Gmail** | Search terms | IMAP search | Email headers |
| **Scheduler** | Hindi/English text | Regex parsing | datetime, duration |

---

## Detailed Data Flows

### 1. Push-to-Talk (REST) - `App.jsx` → `/api/voice/process`

```mermaid
sequenceDiagram
    participant User
    participant Frontend as App.jsx
    participant API as /api/voice/process
    participant Backend as Voice Pipeline
    
    User->>Frontend: Click mic, speak
    Frontend->>Frontend: MediaRecorder → audio/webm blob
    Frontend->>API: POST multipart (file + history)
    API->>Backend: STT → LLM → TTS
    Backend-->>API: {transcript, response, audio_base64, latency}
    API-->>Frontend: JSON response
    Frontend->>Frontend: Audio(src=base64).play()
    Frontend->>User: Shows transcript + plays audio
```

**Data Formats**:
- **Request**: `multipart/form-data` with `file` (blob), `history` (JSON), `conversation_id`
- **Response**:
```json
{
  "transcript": "Hello, I need help",
  "response": "Sure, how can I assist?",
  "audio_base64": "data:audio/mp3;base64,SUQzBA...",
  "latency": {"stt_ms": 150, "llm_ms": 300, "tts_ms": 200},
  "conversation_id": "uuid"
}
```

---

### 2. Live Call (WebSocket) - `LiveCall.jsx` ↔ `/ws/browser`

```mermaid
sequenceDiagram
    participant Browser
    participant WS as /ws/browser
    participant Pipeline as VoiceSession
    
    Browser->>WS: Connect + token
    WS->>Browser: {"type": "ready", "vad": "silero", "call_id": "a1b2"}
    
    loop Conversation
        Browser->>WS: Binary PCM16 (AudioWorklet)
        WS->>Pipeline: on_audio(pcm)
        Pipeline->>Browser: {"type": "user_speaking"}
        Pipeline->>Browser: {"type": "thinking"}
        Pipeline->>Browser: {"type": "transcript", "role": "user", "text": "..."}
        Pipeline->>Browser: {"type": "agent_text", "text": "..."}
        Pipeline->>Browser: {"type": "audio", "format": "mp3", "data": "base64"}
        Browser->>AudioContext: decodeAudioData → play
        Browser->>WS: {"type": "playback_done"}
    end
    
    Browser->>WS: Close
```

**Message Types**:
| Direction | Type | Payload |
|---|---|---|
| **Server→Client** | `ready` | `vad`, `phone_sim`, `relay`, `call_id` |
| | `user_speaking` | - |
| | `thinking` | - |
| | `transcript` | `role`, `text` |
| | `agent_text` | `text` |
| | `audio` | `format: "mp3"`, `data: "base64"` |
| | `metrics` | `first_audio_ms`, `stt_ms`, `llm_ttft_ms`, `tts_first_ms` |
| | `interrupt` | - |
| | `agent_done` | - |
| | `call_ended` | `reason` |
| | `error` | `message` |
| **Client→Server** | Binary | 16kHz mono PCM16 |
| | `playback_done` | - |
| | `interrupt` | - |

---

### 3. Production Phone Call - Twilio ↔ `/ws/telephony/twilio`

```mermaid
sequenceDiagram
    participant Caller
    participant Twilio
    participant WS as /ws/telephony
    participant Pipeline as PhoneBridge + VoiceSession
    
    Caller->>Twilio: Dials number
    Twilio->>Webhook: POST /telephony/twilio/incoming
    Webhook-->>Twilio: TwiML <Connect><Stream url=wss://...>
    
    Twilio->>WS: WS Connect (media stream)
    Twilio->>WS: {"event": "start", "streamSid": "...", "start": {"callSid": "...", "from": "+91...", "to": "+91..."}}
    
    loop Conversation
        Caller->>Twilio: Speaks
        Twilio->>WS: {"event": "media", "media": {"payload": "base64 μ-law"}}
        WS->>Pipeline: _to_pipeline() → 16kHz float
        Pipeline->>Pipeline: VAD → STT → LLM → TTS
        Pipeline->>WS: _from_session({"type": "audio", "data": "base64 MP3"})
        WS->>Twilio: {"event": "media", "media": {"payload": "base64 μ-law"}}
        Twilio->>Caller: Plays audio
        
        Twilio->>WS: {"event": "mark", "mark": {"name": "m1"}}
        WS->>Pipeline: _on_mark() → playback_done
    end
    
    Caller->>Twilio: Hangs up
    Twilio->>WS: {"event": "stop"}
    WS->>Pipeline: close() → save call record
```

**Audio Format Conversion**:
```
Caller (PSTN) → Twilio (8kHz μ-law) → Base64 → WS
    → PhoneBridge._to_pipeline() → mulaw_decode → resample 8k→16k → float32
    → VoiceSession (16kHz pipeline)
    → TTS → MP3 → miniaudio.decode → PCM16 8kHz
    → mulaw_encode → Base64 → Twilio media event
    → Caller hears 8kHz μ-law
```

---

### 4. RAG Ingestion - `POST /api/kb/upload`

```mermaid
flowchart TD
    Upload[POST /api/kb/upload\nmultipart: file] --> Read[Read bytes ≤10MB]
    Read --> Save[Save to kb_uploads/uuid_filename]
    Save --> Extract[Extract text\nPDF: pypdf\nDOCX: python-docx\nXLSX: openpyxl]
    Extract --> Chunk[Page-aware chunking\n800 chars, 100 overlap]
    Chunk --> Hash[SHA-256 per chunk + doc]
    Hash --> Embed[Batch embed 32 texts\nall-MiniLM-L6-v2]
    Embed --> Store[INSERT kb_documents + kb_chunks\nembedding vector(384)]
    Store --> Invalidate[BM25 cache invalidate]
    Invalidate --> Response{id, filename, chars, chunks, status}
```

**Database Writes**:
```sql
-- kb_documents
INSERT (id, user_id, filename, file_path, chars, chunks, content_hash, status)
VALUES ('uuid', 'user_id', 'faq.pdf', 'kb_uploads/uuid_faq.pdf', 15000, 24, 'sha256...', 'ready');

-- kb_chunks (24 rows)
INSERT (document_id, user_id, idx, text, embedding, page_number, page_end, content_hash)
VALUES ('uuid', 'user_id', 0, 'Consultation fee is ₹500...', '[0.1, -0.2, ...]', 1, 1, 'sha256...');
```

---

### 5. RAG Retrieval + Generation - `POST /api/kb/answer`

```mermaid
flowchart TD
    Query[POST /api/kb/answer\n{query, strategy, top_k, user_id}] --> BM25[BM25 Search\nload chunks → score → top 20]
    Query --> Vector[Vector Search\nembed query → cosine similarity → top 20]
    BM25 --> RRF[Reciprocal Rank Fusion\nk=10]
    Vector --> RRF
    RRF --> TopK[Top 8 by fused score]
    TopK --> Filter[Filter score ≥ 0.001]
    Filter --> Context[Build context\n[Source 1] doc (p.1): text]
    Context --> LLM[Groq GPT-OSS\nwith citation prompt]
    LLM --> Parse[Extract [Source N] citations]
    Parse --> Confidence[Calc confidence\navg citation scores]
    Confidence --> Response{answer, citations, confidence, abstention}
```

**Response Format**:
```json
{
  "answer": "The consultation fee is ₹500 for 30 minutes.",
  "citations": [
    {
      "claim": "The consultation fee is ₹500 for 30 minutes.",
      "document_filename": "pricing.pdf",
      "page_number": 1,
      "chunk_id": 5,
      "evidence_text": "Consultation: ₹500 (30 min)",
      "score": 0.87,
      "source": "hybrid"
    }
  ],
  "retrieval_strategy": "hybrid_rrf",
  "retrieved_chunks_count": 4,
  "confidence": 0.87,
  "abstention_reason": null
}
```

---

### 6. WhatsApp Relay - Owner Reply Flow

```mermaid
sequenceDiagram
    participant Owner
    participant Twilio
    participant Webhook as /webhooks/twilio-whatsapp
    participant RH as RelayHub
    participant VS as VoiceSession
    
    Owner->>Twilio: Types reply in WhatsApp
    Twilio->>Webhook: POST form (From=whatsapp:+91..., Body="Book for 4pm")
    Webhook->>Webhook: Validate X-Twilio-Signature
    Webhook->>Webhook: Match From → User.whatsapp_number
    Webhook->>RH: handle_owner_message("Book for 4pm", profile)
    RH->>RH: Parse command? (/book, /msg, /end, /transfer)
    RH->>VS: on_owner_message("Book for 4pm")
    VS->>VS: _speak_owner_reply() → LLM rephrase → TTS
    VS->>Pipeline: Audio chunks
    Pipeline->>Twilio: Media stream audio
    Twilio->>Caller: Hears "Booking confirmed for 4pm"
```

**Owner Commands**:
| Command | Parsed By | Action |
|---|---|---|
| `/book kal 4pm` | `pipeline/commands.py` | `BusinessAgent._book()` |
| `/msg` | `RelayHub` | `VoiceSession._take_message("owner")` |
| `/end` | `RelayHub` | `VoiceSession._finish(goodbye, "owner_end")` |
| `/transfer` | `RelayHub` | `VoiceSession._transfer()` |
| `/help` | `RelayHub` | Sends `HELP` text back |

---

### 7. Appointment Booking Flow

```mermaid
sequenceDiagram
    participant Caller
    participant VS as VoiceSession
    participant BA as BusinessAgent
    participant Cal as GoogleCalendar
    participant Owner
    
    Caller->>VS: "Book consultation for tomorrow 4pm"
    VS->>BA: handle_turn(text)
    BA->>BA: _looks_like_action() → True
    BA->>LLM: Generate with tools prompt
    LLM-->>BA: ACTION {"tool": "check_slots", "day": "tomorrow", "service": "Consultation"}
    BA->>BA: run_tool(check_slots)
    BA->>Cal: busy(start, end)
    Cal-->>BA: Free slots
    BA-->>LLM: TOOL RESULT "Free for Consultation tomorrow: 4pm, 4:30pm"
    LLM-->>BA: "We have 4pm or 4:30pm tomorrow. Which works?"
    BA->>VS: Speaks to caller
    Caller->>VS: "4pm please"
    VS->>BA: handle_turn("4pm")
    LLM-->>BA: ACTION {"tool": "book", "day": "tomorrow", "time": "4pm", "service": "Consultation", "name": "Rajesh"}
    BA->>BA: run_tool(book)
    BA->>Cal: create_event(...)
    Cal-->>BA: Event created
    BA->>Owner: WhatsApp "📅 New appointment: Consultation, Tomorrow 4pm, Rajesh"
    BA->>VS: Speaks "Your consultation is booked for tomorrow at 4pm"
```

---

## Data Storage Formats

### Audio
| Stage | Format | Sample Rate | Channels |
|---|---|---|---|
| Browser Capture | PCM16 (WebM/Opus) | 48kHz → 16kHz | Mono |
| Pipeline Internal | float32 numpy | 16kHz | Mono |
| Twilio Inbound | μ-law (base64) | 8kHz | Mono |
| Twilio Outbound | μ-law (base64) | 8kHz | Mono |
| TTS Output | MP3 | 24kHz | Mono |
| Phone Output | PCM16 → μ-law | 8kHz | Mono |

### Text
| Data | Encoding | Notes |
|---|---|---|
| Transcripts | UTF-8 | Hindi (Devanagari) + English |
| LLM Messages | UTF-8 JSON | System + user + assistant |
| KB Chunks | UTF-8 | Stored as TEXT in PG |
| Embeddings | JSON array[float] | pgvector `vector(384)` |
| Phone Numbers | E.164 | `+919876543210` |

### Timestamps
| Storage | Format | Timezone |
|---|---|---|
| Database | `TIMESTAMPTZ` | UTC (stored), Asia/Kolkata (display) |
| API Response | ISO 8601 | UTC with offset |
| Scheduler | `datetime` | Asia/Kolkata (via `ZoneInfo`) |

---

## Data Validation Points

| Layer | Validation |
|---|---|
| **Frontend** | File type/size, required fields, email format |
| **API (Pydantic)** | Request body schema, field constraints, enums |
| **Service** | Business logic (booking rules, phone format) |
| **Database** | NOT NULL, UNIQUE, FK, CHECK constraints |
| **External** | Twilio signature, Google API responses |

---

## Identified Data Flow Issues

| Issue | Location | Impact |
|---|---|---|
| **No request ID propagation** | Across services | Hard to trace requests in logs |
| **Audio format hardcoded** | `telephony.py` | Exotel support incomplete |
| **BM25 cache per-user only** | `business/bm25.py` | No global cache warming |
| **Vector search loads all embeddings** | `retrieval.py:158` | O(n) memory for large KBs |
| **No structured logging** | All services | Debugging production issues hard |
| **Phone number normalization** | Multiple locations | Inconsistent formats possible |