# Complete API Reference

## Overview

All endpoints are prefixed based on their router registration. Authentication via `Authorization: Bearer <token>` header unless noted.

**Base URL**: `http://localhost:8000` (dev) or `https://your-domain.com` (prod)

---

## Health & Root

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/` | No | API info |
| GET | `/health` | No | Health check |

**Response** (`/health`):
```json
{ "status": "healthy" }
```

---

## Telephony (Twilio)

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/telephony/twilio/incoming` | Twilio Signature | Incoming call webhook → returns TwiML |
| WS | `/ws/telephony/{provider}/{token}` | HMAC Token | Media stream (provider: twilio\|exotel) |

### Twilio Incoming Webhook
**Request**: `application/x-www-form-urlencoded` (Twilio form)
- `From`: Caller number
- `To`: Called number (your Twilio number)

**Response**: TwiML XML connecting to media stream
```xml
<Response><Connect><Stream url="wss://.../ws/telephony/twilio/{token}">
<Parameter name="from" value="+919876543210"/>
<Parameter name="to" value="+919876500000"/>
</Stream></Connect></Response>
```

### Media Stream WebSocket
**Protocol**: JSON over WebSocket
- **Inbound** (Twilio → Server):
  - `start`: `{streamSid, start: {callSid, from, to, customParameters}}`
  - `media`: `{media: {payload: "base64 μ-law audio"}}`
  - `mark`: `{mark: {name: "m1"}}`
  - `stop`: `{}`
- **Outbound** (Server → Twilio):
  - `media`: `{event: "media", streamSid, media: {payload: "base64 μ-law"}}`
  - `mark`: `{event: "mark", streamSid, mark: {name: "m1"}}`
  - `clear`: `{event: "clear", streamSid}` (barge-in)

---

## Browser WebSocket (Test Client)

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| WS | `/ws/browser` | Token query | Live streaming voice test |

### Query Parameters
| Param | Type | Default | Description |
|---|---|---|---|
| `phone` | boolean | `false` | Simulate 8kHz phone line |
| `relay` | boolean | `true` | Enable WhatsApp relay |
| `caller` | string | `""` | Pretend caller number (test VIP/blocked) |
| `token` | string | `""` | JWT token for specific account |

### Message Protocol
**Client → Server**:
- Binary: 16kHz mono PCM16 audio frames
- Text: `{"type": "playback_done"}` or `{"type": "interrupt"}`

**Server → Client**:
```json
{"type": "ready", "vad": "silero", "phone_sim": false, "relay": true, "call_id": "a1b2"}
{"type": "user_speaking"}
{"type": "thinking"}
{"type": "transcript", "role": "user", "text": "Hello"}
{"type": "agent_text", "text": "Hi there!"}
{"type": "audio", "format": "mp3", "data": "base64..."}
{"type": "metrics", "first_audio_ms": 450, "stt_ms": 120, "llm_ttft_ms": 200, "tts_first_ms": 130}
{"type": "interrupt"}
{"type": "agent_done"}
{"type": "call_ended", "reason": "timeout"}
{"type": "error", "message": "..."}
```

---

## Webhooks (Owner Replies)

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/webhooks/twilio-whatsapp` | Twilio Signature | Owner WhatsApp reply → relay to call |

### WhatsApp Webhook
**Request**: `application/x-www-form-urlencoded`
- `From`: `whatsapp:+919876543210` (owner's WhatsApp)
- `Body`: Reply text (or `/command`)

**Response**: Empty TwiML `<Response></Response>`

**Commands**:
- `/book kal 4pm` - Book appointment
- `/msg` - Take message
- `/end` - End call
- `/transfer` - Transfer to phone
- `/help` - Show commands

---

## Calls API

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/calls` | Yes | List calls (filters, pagination) |
| GET | `/api/calls/{call_id}` | Yes | Call detail (transcript, metrics, cost) |

### List Calls (`GET /api/calls`)
**Query Parameters**:
| Param | Type | Description |
|---|---|---|
| `limit` | int (1-100) | Default 20 |
| `offset` | int | Default 0 |
| `q` | string | Search transcript, purpose, caller |
| `outcome` | string | `relayed\|transferred\|message\|booked\|spam\|failed` |
| `caller` | string | Caller number or name |
| `since` | date (YYYY-MM-DD) | Start date |
| `until` | date (YYYY-MM-DD) | End date (exclusive) |

**Response**:
```json
[
  {
    "id": "uuid",
    "code": "CA1234",
    "source": "twilio",
    "started_at": "2026-11-20T10:30:00Z",
    "ended_at": "2026-11-20T10:35:00Z",
    "outcome": "relayed",
    "language": "hi",
    "purpose": "Appointment booking",
    "caller_number": "+919876543210",
    "caller_name": "Rajesh",
    "turns": 8,
    "cost_inr": 12.50
  }
]
```

### Get Call Detail (`GET /api/calls/{call_id}`)
**Response**:
```json
{
  "id": "uuid",
  "code": "CA1234",
  "started_at": "...",
  "ended_at": "...",
  "outcome": "relayed",
  "language": "hi",
  "purpose": "Appointment booking",
  "caller_number": "+919876543210",
  "caller_name": "Rajesh",
  "transcript": [
    {"speaker": "caller", "text": "Hello", "at": "..."},
    {"speaker": "agent", "text": "Hi, how can I help?", "at": "..."},
    {"speaker": "owner", "text": "Book for tomorrow 4pm", "at": "..."}
  ],
  "relay_messages": [
    {"direction": "out", "channel": "twilio_whatsapp", "body": "Caller says...", "at": "..."},
    {"direction": "in", "channel": "twilio_whatsapp", "body": "/book kal 4pm", "at": "..."}
  ],
  "messages_taken": ["Caller wants appointment"],
  "appointments": [{"service": "Consultation", "start": "...", "status": "confirmed"}],
  "latency": {"stt": {"p50": 120, "p95": 200}, "llm_ttft": {...}, "tts": {...}, "first_audio": {...}},
  "barge_ins": 1,
  "cost": {"total_inr": 12.50, "stt_seconds": 45.2, "llm_tokens": 1200, "tts_chars": 800, "messages": 2}
}
```

---

## Contacts API

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/contacts` | Yes | List contacts |
| POST | `/api/contacts` | Yes | Create contact |
| PATCH | `/api/contacts/{id}` | Yes | Update contact |
| DELETE | `/api/contacts/{id}` | Yes | Delete contact |

### Contact Object
```json
{
  "id": "uuid",
  "name": "VIP Client",
  "phone": "+919876543210",
  "email": "client@example.com",
  "is_vip": true,
  "is_blocked": false
}
```

---

## Settings API

| Method | Endpoint | Auth | Role | Purpose |
|---|---|---|---|---|
| GET | `/api/settings` | Yes | Any | Get agent settings |
| PUT | `/api/settings` | Yes | Admin | Update settings |

### Settings Object (GET)
```json
{
  "user_id": "uuid",
  "owner_name": "Dr. Sharma",
  "owner_phone": "+919876500000",
  "owner_whatsapp": "+919876500000",
  "agent_name": "Riya",
  "greeting": "नमस्ते! मैं Riya हूँ...",
  "rules": "Never promise medical advice",
  "tone": "professional",
  "default_language": "hi",
  "mode": "business",
  "relay_enabled": true,
  "relay_timeout_s": 30,
  "rephrase": true,
  "spam_check": true,
  "vip_auto_transfer": false,
  "max_call_s": 300,
  "working_hours": "10:00-19:00",
  "working_days": "mon,tue,wed,thu,fri,sat",
  "meeting_minutes": 30,
  "timezone": "Asia/Kolkata",
  "tools": {"calendar": true, "gmail": true, "contacts": true, "spam_check": true, "transfer": true, "booking": true, "faq": true, "followup": true},
  "calendar_id": "user@gmail.com",
  "gmail_connected": true,
  "role": "owner",
  "all_tools": ["calendar", "gmail", "contacts", "spam_check", "transfer", "booking", "faq", "followup"]
}
```

### Update Settings (PUT) - Partial Update
**Request**: Any subset of fields (empty string = clear to default)
```json
{
  "agent_name": "Priya",
  "relay_timeout_s": 45,
  "tools": {"faq": false}
}
```

**Validation**:
- `default_language`: `hi` or `en`
- `mode`: `personal` or `business`
- `working_hours`: `HH:MM-HH:MM` format
- `working_days`: comma-separated `mon,tue,wed...`
- `greeting`: Must contain "AI" or "एआई"
- `owner_phone`, `owner_whatsapp`: Valid phone format

---

## Integrations API

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/integrations` | Yes | List connected integrations |
| POST | `/api/integrations/google` | Yes | Connect Google Calendar |
| POST | `/api/integrations/gmail` | Yes | Connect Gmail (app password) |
| DELETE | `/api/integrations/{id}` | Yes | Disconnect |

### Google Calendar Connect
**Request**:
```json
{ "calendar_id": "user@gmail.com" }
```
**Response**: Integration object with `config: {calendar_id: "..."}`

### Gmail Connect
**Request**:
```json
{ "address": "user@gmail.com", "app_password": "abcd efgh ijkl mnop" }
```
**Response**: Integration object (password encrypted in DB)

---

## Metrics API

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/metrics/summary` | Yes | Aggregate metrics |
| GET | `/api/metrics/calls` | Yes | Per-call metrics |
| GET | `/api/metrics/latency` | Yes | Latency percentiles |

---

## Account API

| Method | Endpoint | Auth | Role | Purpose |
|---|---|---|---|---|
| GET | `/api/account/export` | Yes | Owner | Export all account data (JSON) |
| DELETE | `/api/account` | Yes | Owner | Erase all account data (DPDP) |
| GET | `/api/account/audit` | Yes | Admin | Audit log |
| GET | `/api/team` | Yes | Staff | List team members |
| POST | `/api/team` | Yes | Admin | Add team member |
| DELETE | `/api/team/{id}` | Yes | Admin | Remove team member |

### Data Export (`GET /api/account/export`)
**Response**: Complete JSON of all user's data across all tables

### Data Erasure (`DELETE /api/account`)
**Request**: `{"confirm": "DELETE"}`
**Response**: `{"deleted": true}`

### Team Member
```json
{ "email": "staff@example.com", "name": "Staff Name", "role": "staff|admin" }
```

---

## Business API

### Business Profile
| Method | Endpoint | Auth | Role | Purpose |
|---|---|---|---|---|
| GET | `/api/business` | Yes | Any | Get business profile |
| PUT | `/api/business` | Yes | Admin | Create/update profile |

### Business Profile Object
```json
{
  "name": "Sharma Clinic",
  "category": "clinic",
  "address": "123 Main St, Mumbai",
  "about": "Multi-specialty clinic",
  "hours": {"mon": "10:00-19:00", "tue": "10:00-19:00", ...},
  "services": [{"name": "Consultation", "minutes": 30, "price": "₹500"}],
  "fees_note": "Cash and UPI accepted",
  "slot_capacity": 1,
  "booking_enabled": true,
  "faq_enabled": true,
  "staff_phone": "+919876511111",
  "staff_whatsapp": "+919876511111,+919876522222",
  "followup_enabled": true,
  "followup_text": "Thanks for calling..."
}
```

### Appointments
| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/appointments` | Yes | List appointments (date range) |
| GET | `/api/appointments/slots` | Yes | Free slots for day/service |
| POST | `/api/appointments` | Yes | Book appointment |
| PATCH | `/api/appointments/{id}` | Yes | Update status |

#### Free Slots (`GET /api/appointments/slots?day=2026-11-25&service=Consultation`)
**Response**:
```json
{
  "day": "2026-11-25",
  "service": "Consultation",
  "minutes": 30,
  "starts": ["2026-11-25T10:00:00+05:30", "2026-11-25T10:30:00+05:30"]
}
```

#### Book Appointment (`POST /api/appointments`)
**Request**:
```json
{
  "service": "Consultation",
  "day": "2026-11-25",
  "time": "4pm",
  "customer_name": "Rajesh Kumar",
  "customer_phone": "+919876543210",
  "notes": "First visit"
}
```
**Response**: Appointment object with `id`, `start`, `end`, `status: "confirmed"`

---

## Knowledge Base API

| Method | Endpoint | Auth | Role | Purpose |
|---|---|---|---|---|
| GET | `/api/kb` | Yes | Any | List documents |
| POST | `/api/kb/upload` | Yes | Admin | Upload document (multipart) |
| POST | `/api/kb/text` | Yes | Admin | Add typed FAQ |
| GET | `/api/kb/{doc_id}/chunks` | Yes | Any | View document chunks |
| POST | `/api/kb/{doc_id}/reprocess` | Yes | Admin | Reprocess document |
| DELETE | `/api/kb/{doc_id}` | Yes | Admin | Delete document |
| GET | `/api/kb/search` | Yes | Any | Search KB (BM25) |
| POST | `/api/kb/answer` | Yes | Any | RAG grounded answer |

### Upload Document (`POST /api/kb/upload`)
**Request**: `multipart/form-data` with `file` (PDF, TXT, MD, CSV, DOCX, XLSX ≤10MB)
**Query**: `user_id` (for multi-user; optional if authenticated)

**Response**:
```json
{
  "id": "uuid",
  "filename": "faq.pdf",
  "chars": 15000,
  "chunks": 24,
  "status": "ready",
  "file_path": "kb_uploads/uuid_faq.pdf"
}
```

### RAG Answer (`POST /api/kb/answer`)
**Request**:
```json
{
  "query": "What is the consultation fee?",
  "strategy": "hybrid_rrf",
  "top_k": 8,
  "user_id": "uuid"
}
```

**Response**:
```json
{
  "answer": "The consultation fee is ₹500 for a 30-minute session.",
  "citations": [
    {
      "claim": "The consultation fee is ₹500 for a 30-minute session.",
      "document_filename": "pricing.pdf",
      "page_number": 1,
      "page_end": 1,
      "chunk_id": 5,
      "document_id": "uuid",
      "evidence_text": "Consultation: ₹500 (30 minutes)",
      "score": 0.87,
      "source": "hybrid"
    }
  ],
  "retrieval_strategy": "hybrid_rrf",
  "retrieved_chunks_count": 4,
  "confidence": 0.87,
  "abstention_reason": null,
  "raw_retrieval_results": [...]
}
```

### Search KB (`GET /api/kb/search?q=consultation fee`)
**Response**: `{ "query": "...", "results": ["chunk text 1", "chunk text 2"] }` (legacy BM25 only)

---

## Voice Processing API (Legacy Push-to-Talk)

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/voice/process` | No | Process audio blob (STT→LLM→TTS) |

### Request
**Content-Type**: `multipart/form-data`
- `file`: Audio blob (webm/mp4/ogg)
- `history`: JSON array of previous messages (optional)
- `conversation_id`: String (optional)

### Response
```json
{
  "transcript": "Hello, I need an appointment",
  "response": "Sure, I can help with that. What day works for you?",
  "audio_base64": "base64 MP3 audio",
  "latency": {"stt_ms": 150, "llm_ms": 300, "tts_ms": 200},
  "conversation_id": "uuid"
}
```

---

## Authentication API (Frontend)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/request-code` | Request email OTP |
| POST | `/api/auth/verify` | Verify OTP, return JWT |
| POST | `/api/auth/refresh` | Refresh access token |
| POST | `/api/auth/logout` | Invalidate token |
| POST | `/api/auth/ws-ticket` | Get WS ticket for LiveCall |
| POST | `/api/auth/switch-organization` | Switch active org |
| GET | `/api/auth/me` | Get current user profile |
| GET | `/api/organizations` | List user's organizations |
| POST | `/api/admin/login` | Admin password login |

---

## Error Response Format

All errors follow this structure:
```json
{
  "error": {
    "code": "HTTP_404|VALIDATION_ERROR|INTERNAL_SERVER_ERROR",
    "message": "Human-readable message",
    "details": [...]  // Only for VALIDATION_ERROR
  }
}
```

### Common Error Codes
| Code | HTTP Status | Cause |
|---|---|---|
| `HTTP_400` | 400 | Bad request (validation failed) |
| `HTTP_401` | 401 | Invalid/expired token |
| `HTTP_403` | 403 | Insufficient role |
| `HTTP_404` | 404 | Resource not found |
| `HTTP_409` | 409 | Conflict (e.g., booking slot taken) |
| `HTTP_413` | 413 | File too large |
| `HTTP_422` | 422 | Validation error (Pydantic) |
| `HTTP_500` | 500 | Internal server error |
| `VALIDATION_ERROR` | 422 | Pydantic validation details |

---

## Unused / Disconnected Endpoints

| Endpoint | Status | Notes |
|---|---|---|
| `GET /api/menu` | ❌ | Legacy from README, not implemented |
| `POST /api/orders` | ❌ | Legacy from README, not implemented |
| `GET /api/orders` | ❌ | Legacy from README, not implemented |
| `/api/voice/process` | ⚠️ | Legacy push-to-talk, not used by LiveCall |

---

## Missing Endpoints (Planned)

| Endpoint | Purpose |
|---|---|
| `GET /api/agents` | List configured agents |
| `POST /api/agents` | Create agent profile |
| `GET /api/analytics/usage` | Usage statistics |
| `GET /api/analytics/costs` | Cost breakdown |
| `POST /api/webhooks/exotel` | Exotel incoming call |
| `GET /api/calls/{id}/recording` | Download call recording |