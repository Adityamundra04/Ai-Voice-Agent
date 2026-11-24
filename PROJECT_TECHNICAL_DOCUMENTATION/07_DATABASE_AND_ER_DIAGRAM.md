# Database Schema and ER Diagram

## Database Engine & Connection

| Property | Value |
|---|---|
| **Engine** | PostgreSQL 16 |
| **Extension** | pgvector (for embeddings) |
| **ORM** | SQLAlchemy 2.0 (async) |
| **Connection Pool** | `create_async_engine` with `pool_pre_ping=True` |
| **Session** | `async_sessionmaker(expire_on_commit=False)` |
| **Migrations** | Alembic (5 versions) |

### Connection Configuration
```python
# backend/db/base.py
DATABASE_URL = "postgresql+asyncpg://voice:voice@127.0.0.1:5433/voice_agent"
# From .env: DATABASE_URL=postgresql+asyncpg://voice:voice@127.0.0.1:5433/voice_agent
```

---

## Complete Table Reference

### Core Tables

#### `users`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | Unique user identifier |
| `name` | VARCHAR(120) | NOT NULL | Display name |
| `email` | VARCHAR(255) | UNIQUE, NULL | Login email |
| `phone` | VARCHAR(20) | NULL | Phone number (E.164) |
| `whatsapp_number` | VARCHAR(20) | NULL | WhatsApp number (E.164) |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | Record creation |

#### `agent_profiles`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `user_id` | VARCHAR(36) | PK, FK→users.id | Owner reference |
| `agent_name` | VARCHAR(60) | DEFAULT 'Riya' | AI assistant name |
| `greeting` | TEXT | NULL | Custom greeting (must mention AI) |
| `languages` | VARCHAR(20) | DEFAULT 'hi,en' | Supported languages |
| `tone` | VARCHAR(60) | NULL | Tone instruction |
| `rules` | TEXT | NULL | Custom rules for agent |
| `relay_timeout_s` | INTEGER | DEFAULT 20 | Owner reply timeout |
| `working_hours` | JSON | NULL | `{"mon": "10:00-19:00", ...}` |
| `max_call_s` | INTEGER | DEFAULT 300 | Max call duration |
| `mode` | VARCHAR(10) | DEFAULT 'personal' | `personal` \| `business` |
| `default_language` | VARCHAR(5) | NULL | `hi` \| `en` |
| `relay_enabled` | BOOLEAN | NULL | Override .env RELAY_ENABLED |
| `rephrase` | BOOLEAN | NULL | Override .env RELAY_REPHRASE |
| `spam_check` | BOOLEAN | NULL | Override .env SPAM_CHECK |
| `vip_auto_transfer` | BOOLEAN | NULL | Override .env VIP_AUTO_TRANSFER |
| `working_days` | VARCHAR(40) | NULL | `mon,tue,wed,thu,fri,sat` |
| `meeting_minutes` | INTEGER | NULL | Default meeting length |
| `tools` | JSON | NULL | `{"calendar": true, "faq": true, ...}` |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `phone_numbers`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | |
| `user_id` | VARCHAR(36) | FK→users.id, INDEX | Owner |
| `provider` | VARCHAR(20) | NOT NULL | `twilio` \| `exotel` |
| `number` | VARCHAR(20) | UNIQUE | E.164 format |
| `forwarding_enabled` | BOOLEAN | DEFAULT true | |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `contacts`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | |
| `user_id` | VARCHAR(36) | FK→users.id, INDEX | Owner |
| `name` | VARCHAR(120) | NOT NULL | Contact name |
| `phone` | VARCHAR(20) | INDEX, NULL | E.164 |
| `email` | VARCHAR(255) | NULL | |
| `is_vip` | BOOLEAN | DEFAULT false | Priority relay |
| `is_blocked` | BOOLEAN | DEFAULT false | Auto-reject |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `integrations`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | |
| `user_id` | VARCHAR(36) | FK→users.id, INDEX | Owner |
| `type` | VARCHAR(20) | NOT NULL | `google` \| `gmail` \| `whatsapp` |
| `encrypted_tokens` | TEXT | NULL | Fernet-encrypted secrets |
| `scopes` | TEXT | NULL | OAuth scopes (unused) |
| `config` | JSON | NULL | Non-secret config (calendar_id, etc.) |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

---

### Call Tables

#### `calls`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | Call ID |
| `user_id` | VARCHAR(36) | FK→users.id, INDEX | Owner |
| `provider_call_id` | VARCHAR(80) | INDEX, NULL | Twilio CallSid |
| `caller_number` | VARCHAR(20) | INDEX, NULL | E.164 |
| `caller_name` | VARCHAR(120) | NULL | From contacts or extracted |
| `purpose` | TEXT | NULL | First caller utterance |
| `language` | VARCHAR(5) | NULL | `hi` \| `en` |
| `started_at` | TIMESTAMPTZ | DEFAULT now() | Call start |
| `ended_at` | TIMESTAMPTZ | NULL | Call end |
| `outcome` | VARCHAR(20) | NULL | `relayed\|transferred\|message\|booked\|spam\|failed` |
| `recording_url` | TEXT | NULL | Not implemented |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `call_turns`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | Turn sequence |
| `call_id` | VARCHAR(36) | FK→calls.id, INDEX | Parent call |
| `user_id` | VARCHAR(36) | INDEX | Owner (tenant isolation) |
| `speaker` | VARCHAR(10) | NOT NULL | `caller` \| `agent` \| `owner` |
| `text` | TEXT | NOT NULL | Transcript text |
| `started_at` | TIMESTAMPTZ | DEFAULT now() | Turn timestamp |
| `interrupted` | BOOLEAN | DEFAULT false | Barge-in occurred |

#### `relay_messages`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | |
| `call_id` | VARCHAR(36) | FK→calls.id, INDEX | Parent call |
| `user_id` | VARCHAR(36) | INDEX | Owner |
| `direction` | VARCHAR(3) | NOT NULL | `out` (to owner) \| `in` (from owner) |
| `channel` | VARCHAR(40) | NOT NULL | `twilio_whatsapp` \| `sms` |
| `body` | TEXT | NOT NULL | Message content |
| `provider_msg_id` | VARCHAR(120) | NULL | Twilio MessageSid |
| `status` | VARCHAR(20) | NULL | Delivery status |
| `sent_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `messages_taken`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | |
| `call_id` | VARCHAR(36) | FK→calls.id, INDEX | Parent call |
| `user_id` | VARCHAR(36) | INDEX | Owner |
| `caller_name` | VARCHAR(120) | NULL | |
| `callback_number` | VARCHAR(20) | NULL | |
| `message` | TEXT | NOT NULL | Full message |
| `urgency` | VARCHAR(10) | NULL | |
| `handled` | BOOLEAN | DEFAULT false | Owner acknowledged |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `call_metrics`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `call_id` | VARCHAR(36) | PK, FK→calls.id | |
| `user_id` | VARCHAR(36) | INDEX | Owner |
| `stages` | JSON | NOT NULL | `{"stt": {"p50": 120, "p95": 200}, ...}` |
| `barge_ins` | INTEGER | DEFAULT 0 | Interruption count |

#### `call_costs`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `call_id` | VARCHAR(36) | PK, FK→calls.id | |
| `user_id` | VARCHAR(36) | INDEX | Owner |
| `asr_seconds` | FLOAT | DEFAULT 0 | STT audio duration |
| `llm_tokens` | INTEGER | DEFAULT 0 | Input + output tokens |
| `tts_chars` | INTEGER | DEFAULT 0 | Characters synthesized |
| `telephony_minutes` | FLOAT | DEFAULT 0 | Twilio call minutes |
| `messages` | INTEGER | DEFAULT 0 | WhatsApp/SMS count |
| `total_inr` | FLOAT | DEFAULT 0 | Total cost in INR |

---

### Business Tables

#### `business_profiles`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `user_id` | VARCHAR(36) | PK, FK→users.id | Owner |
| `name` | VARCHAR(120) | NOT NULL | Business name |
| `category` | VARCHAR(40) | NULL | `clinic` \| `salon` \| `coaching` \| `other` |
| `address` | TEXT | NULL | Physical address |
| `about` | TEXT | NULL | Description |
| `hours` | JSON | NULL | `{"mon": "10:00-19:00", "sun": ""}` |
| `services` | JSON | NULL | `[{"name": "...", "minutes": 30, "price": "₹500"}]` |
| `fees_note` | TEXT | NULL | Payment info |
| `slot_capacity` | INTEGER | DEFAULT 1 | Parallel appointments |
| `booking_enabled` | BOOLEAN | DEFAULT true | |
| `faq_enabled` | BOOLEAN | DEFAULT true | |
| `staff_phone` | VARCHAR(20) | NULL | Transfer target |
| `staff_whatsapp` | TEXT | NULL | Comma-separated staff WhatsApp |
| `followup_enabled` | BOOLEAN | DEFAULT false | |
| `followup_text` | TEXT | NULL | SMS template |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `appointments`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | |
| `user_id` | VARCHAR(36) | FK→users.id, INDEX | Owner |
| `call_id` | VARCHAR(36) | FK→calls.id, INDEX, NULL | Source call |
| `service` | VARCHAR(120) | NOT NULL | Service name |
| `start` | TIMESTAMPTZ | NOT NULL, INDEX | Appointment start |
| `end` | TIMESTAMPTZ | NOT NULL | Appointment end |
| `customer_name` | VARCHAR(120) | NULL | |
| `customer_phone` | VARCHAR(20) | NULL | |
| `status` | VARCHAR(12) | DEFAULT 'confirmed' | `confirmed\|cancelled\|done` |
| `notes` | TEXT | NULL | |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `bookings` (legacy - kept for compatibility)
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | |
| `call_id` | VARCHAR(36) | FK→calls.id, NULL | |
| `user_id` | VARCHAR(36) | INDEX | Owner |
| `calendar_event_id` | VARCHAR(255) | NULL | Google Calendar event ID |
| `start` | TIMESTAMPTZ | NOT NULL | |
| `end` | TIMESTAMPTZ | NOT NULL | |
| `attendee_name` | VARCHAR(120) | NULL | |
| `attendee_email` | VARCHAR(255) | NULL | |
| `status` | VARCHAR(20) | DEFAULT 'confirmed' | |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

---

### Knowledge Base Tables

#### `kb_documents`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | Document ID |
| `user_id` | VARCHAR(36) | FK→users.id, INDEX | Owner |
| `filename` | VARCHAR(255) | NOT NULL | Original filename |
| `file_path` | VARCHAR(500) | NULL | Local path for reprocessing |
| `chars` | INTEGER | DEFAULT 0 | Total characters |
| `chunks` | INTEGER | DEFAULT 0 | Number of chunks |
| `content_hash` | VARCHAR(64) | INDEX, NULL | SHA-256 for dedup |
| `status` | VARCHAR(20) | DEFAULT 'processing' | `processing\|ready\|failed` |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

**Unique Constraint**: `(user_id, content_hash)` - prevents duplicate uploads per user

#### `kb_chunks`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | Chunk ID |
| `document_id` | VARCHAR(36) | FK→kb_documents.id, INDEX | Parent document |
| `user_id` | VARCHAR(36) | INDEX | Owner (tenant isolation) |
| `idx` | INTEGER | NOT NULL | Chunk sequence |
| `text` | TEXT | NOT NULL | Chunk content |
| `embedding` | VECTOR(384) | NULL | pgvector embedding |
| `page_number` | INTEGER | NULL | Source page start |
| `page_end` | INTEGER | NULL | Source page end |
| `content_hash` | VARCHAR(64) | NULL | SHA-256 of chunk text |

**Indexes**:
- `ix_kb_chunks_embedding` - IVFFLAT on embedding (vector_cosine_ops)
- `ix_kb_chunks_page` - on page_number
- `ix_kb_chunks_content_hash` - on content_hash

---

### Auth & Audit Tables

#### `login_codes`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | |
| `email` | VARCHAR(255) | INDEX | User email |
| `code_hash` | VARCHAR(64) | NOT NULL | SHA-256 of OTP |
| `expires_at` | TIMESTAMPTZ | NOT NULL | Expiry timestamp |
| `attempts` | INTEGER | DEFAULT 0 | Failed attempts |

#### `memberships`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PK, UUID | |
| `business_id` | VARCHAR(36) | FK→users.id, INDEX | Business owner |
| `email` | VARCHAR(255) | INDEX | Staff email |
| `name` | VARCHAR(120) | NULL | Staff name |
| `role` | VARCHAR(10) | DEFAULT 'staff' | `admin` \| `staff` |
| `created_at` | TIMESTAMPTZ | DEFAULT now() | |

#### `audit_log`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | INTEGER | PK, AUTOINCREMENT | |
| `user_id` | VARCHAR(36) | INDEX | Owner |
| `actor` | VARCHAR(255) | NOT NULL | Email or `owner\|agent\|system` |
| `action` | VARCHAR(60) | NOT NULL | `settings_changed`, `kb_uploaded`, etc. |
| `details` | JSON | NULL | Extra context |
| `at` | TIMESTAMPTZ | DEFAULT now() | Timestamp |

---

## ER Diagram (Mermaid)

```mermaid
erDiagram
    USER ||--|| AGENT_PROFILE : "1:1"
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
    CALL ||--|| CALL_METRICS : "1:1"
    CALL ||--|| CALL_COST : "1:1"
    APPOINTMENT }|--o| CALL : "N:1 (optional)"

    MEMBERSHIP {
        string id PK
        string business_id FK
        string email
        string name
        string role
    }

    USER {
        string id PK
        string name
        string email UK
        string phone
        string whatsapp_number
        datetime created_at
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
        string mode
        string default_language
        bool relay_enabled
        bool rephrase
        bool spam_check
        bool vip_auto_transfer
        string working_days
        int meeting_minutes
        json tools
        datetime created_at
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
        datetime created_at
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
        datetime created_at
    }

    KB_CHUNK {
        int id PK
        string document_id FK
        string user_id FK
        int idx
        text text
        vector embedding
        int page_number
        int page_end
        string content_hash
    }

    CALL {
        string id PK
        string user_id FK
        string provider_call_id
        string caller_number
        string caller_name
        text purpose
        string language
        datetime started_at
        datetime ended_at
        string outcome
        string recording_url
        datetime created_at
    }

    CALL_TURN {
        int id PK
        string call_id FK
        string user_id FK
        string speaker
        text text
        datetime started_at
        bool interrupted
    }

    RELAY_MESSAGE {
        int id PK
        string call_id FK
        string user_id FK
        string direction
        string channel
        text body
        string provider_msg_id
        string status
        datetime sent_at
    }
```

---

## Relationships Explained

| Parent | Child | Relationship | Cascade |
|---|---|---|---|
| `users` | `agent_profiles` | 1:1 | `CASCADE` delete |
| `users` | `phone_numbers` | 1:N | `CASCADE` delete |
| `users` | `contacts` | 1:N | `CASCADE` delete |
| `users` | `integrations` | 1:N | `CASCADE` delete |
| `users` | `calls` | 1:N | `CASCADE` delete |
| `users` | `appointments` | 1:N | `CASCADE` delete |
| `users` | `business_profiles` | 1:1 | `CASCADE` delete |
| `users` | `kb_documents` | 1:N | `CASCADE` delete |
| `users` | `memberships` | 1:N (as business) | `CASCADE` delete |
| `kb_documents` | `kb_chunks` | 1:N | `CASCADE` delete |
| `calls` | `call_turns` | 1:N | `CASCADE` delete |
| `calls` | `relay_messages` | 1:N | `CASCADE` delete |
| `calls` | `messages_taken` | 1:N | `CASCADE` delete |
| `calls` | `bookings` | 1:N | `SET NULL` on call |
| `calls` | `call_metrics` | 1:1 | `CASCADE` delete |
| `calls` | `call_costs` | 1:1 | `CASCADE` delete |
| `appointments` | `calls` | N:1 | `SET NULL` on call |

---

## Tenant Isolation Enforcement

Every table with user data has `user_id` column. All queries in routers filter by it:

```python
# Example from backend/routes/calls.py:44
user_id = account.user_id
query = select(Call).where(Call.user_id == user_id)
```

```python
# Example from backend/business/kb.py:256
.where(KBDocument.user_id == user_id)
```

```python
# Example from backend/services/rag/retrieval.py:170
.where(KBChunk.user_id == self.user_id)
```

### Profile Resolution (Multi-user Routing)

| Source | Resolution Logic | File |
|---|---|---|
| **WhatsApp message** | Match `From` number to `User.whatsapp_number` | `accounts/resolve.py:22` |
| **Incoming call** | Match `To` number to `PhoneNumber.number` | `accounts/resolve.py:39` |
| **Browser test** | JWT token → `Account.user_id` | `accounts/auth.py:94` |
| **Default (.env owner)** | `recorder.user_id` (bootstrapped) | `db/recorder.py` |

---

## Migration History

| Version | Date | Description |
|---|---|---|
| `0001` | 2026-10-07 | Initial tables (users, calls, contacts, integrations, phone_numbers, bookings, call_costs, call_metrics, call_turns, messages_taken, relay_messages, audit_log) |
| `0002` | 2026-10-11 | Accounts + Business mode (login_codes, memberships, business_profiles, kb_documents, kb_chunks, appointments; agent_profiles additions) |
| `0003` | 2026-10-20 | Schema tweaks (audit_log.actor VARCHAR(255), relay_messages.channel VARCHAR(40)) |
| `0004` | 2026-11-20 | RAG enhancements (kb_chunks.embedding vector(384), page_number, page_end, content_hash; kb_documents.content_hash; indexes) |
| `0005` | 2026-11-23 | KB file tracking (kb_documents.file_path, status) |

---

## Missing Indexes / Optimization Opportunities

| Table | Missing Index | Reason |
|---|---|---|
| `kb_chunks` | HNSW on `embedding` | Faster vector search (commented in migration 0004) |
| `calls` | Composite `(user_id, started_at)` | Faster date-range queries |
| `call_turns` | Composite `(call_id, speaker)` | Faster transcript retrieval |
| `kb_documents` | `(user_id, status)` | Filter by processing status |
| `appointments` | `(user_id, start, status)` | Calendar queries |

---

## Data Lifecycle

### Record Creation
1. **User**: Created on first login (OTP) or by admin via `/api/team`
2. **Call**: Created on `VoiceSession.start()` → `recorder.record("call_started")`
3. **CallTurn**: Created on each speaker turn (`recorder.record("turn")`)
4. **KB Document**: Created on upload → `kb.add_document_enhanced()`
5. **KB Chunk**: Created during ingestion → `EmbeddingPipeline._store_chunks_with_embeddings()`

### Record Updates
| Table | Update Triggers |
|---|---|
| `calls` | `ended_at`, `outcome`, `language`, `purpose` on call end |
| `agent_profiles` | Settings API PUT |
| `business_profiles` | Business API PUT |
| `kb_documents` | `chunks`, `status` after ingestion |
| `appointments` | Status changes (confirmed→cancelled→done) |
| `contacts` | VIP/blocked toggles |

### Record Deletion
| Trigger | Tables Affected |
|---|---|
| **Account erasure** (`DELETE /api/account`) | ALL user tables (cascade) |
| **Transcript retention** (daily job) | `call_turns`, `relay_messages`, `messages_taken` older than 180 days |
| **KB document delete** | `kb_chunks` (cascade) + `kb_documents` |
| **Call delete** | Not implemented (soft delete via outcome) |

---

## Schema Inconsistencies Identified

| Issue | Location | Impact |
|---|---|---|
| `bookings` vs `appointments` | Both exist, overlapping purpose | Legacy `bookings` unused in new code |
| `recording_url` in `calls` | Column exists, never populated | Feature not implemented |
| `kb_documents.status` | Added in migration 0005, but ingestion sets in code | Dual source of truth |
| `content_hash` on `kb_chunks` | Added but not used for chunk-level dedup | Only document-level dedup works |
| `provider_msg_id` in `relay_messages` | Stores Twilio SID, but not used for status updates | Delivery tracking incomplete |