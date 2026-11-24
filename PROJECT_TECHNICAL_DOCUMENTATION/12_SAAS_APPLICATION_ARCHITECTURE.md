# SaaS Application Architecture

## Overview

The AI Voice Agent is designed as a **multi-tenant SaaS platform** from the ground up. Every database row belongs to a `user_id`, enabling complete tenant isolation. The system supports:
- Single-user mode (`.env` owner, no database required)
- Multi-user mode (email OTP signup, organizations, teams)
- Business mode (per-account business profiles, KB, appointments)

---

## Core Entities

```mermaid
erDiagram
    USER ||--|| AGENT_PROFILE : "1:1 settings"
    USER ||--o{ PHONE_NUMBER : "1:N Twilio numbers"
    USER ||--o{ CONTACT : "1:N VIP/Blocked"
    USER ||--o{ INTEGRATION : "1:N Google/Gmail"
    USER ||--o{ CALL : "1:N call history"
    USER ||--o{ BUSINESS_PROFILE : "1:1 business mode"
    USER ||--o{ KB_DOCUMENT : "1:N knowledge base"
    USER ||--o{ APPOINTMENT : "1:N bookings"
    USER ||--o{ MEMBERSHIP : "business_id 1:N team"
    USER ||--o{ AUDIT_LOG : "1:N activity"
    USER ||--o{ LOGIN_CODE : "1:N email OTP"
```

---

## User Lifecycle

### 1. Default Owner (Single-User Mode)
- **Source**: `.env` settings (`OWNER_NAME`, `OWNER_PHONE`, `OWNER_WHATSAPP`, etc.)
- **Database**: Created automatically on first startup via `recorder._ensure_owner()`
- **Auth**: No login needed; `current_account` dependency returns default owner
- **Profile**: `Profile.from_settings()` merges `.env` + DB (DB wins)

### 2. New User Signup (Multi-User Mode)
```python
# Requires ALLOW_SIGNUP=true in .env
POST /api/auth/request-code {email}  # Sends 6-digit OTP via Gmail
POST /api/auth/verify {email, code, name}  # Returns JWT, creates User row
```
- **User Row**: Created on verify with `name`, `email`
- **AgentProfile**: Created with defaults (can customize via settings)
- **Membership**: None initially (user is own business owner)

### 3. Organization & Team
```python
# Owner adds team members
POST /api/team {email, name, role: "staff|admin"}
```
- **Membership**: Links `business_id` (owner's user_id) → staff email
- **Staff Login**: Same OTP flow, JWT includes `role`
- **Access Control**: `require("admin")` / `require("staff")` dependencies

---

## Tenant Isolation

### Database Level
Every table with user data has `user_id` column:
```sql
-- All queries filter by user_id
SELECT * FROM calls WHERE user_id = $1;
SELECT * FROM kb_chunks WHERE user_id = $1;
```

### Profile Resolution
```python
# accounts/profile.py:98
async def load_profile(user_id: str | None) -> Profile:
    # user_id=None → default owner (from .env)
    # user_id="uuid" → load from DB for that user
    # Falls back to .env defaults if DB unavailable
```

### Routing (Multi-User)
| Event | Resolution Logic | File |
|---|---|---|
| **Incoming Call** | Match `To` number → `PhoneNumber.user_id` → load profile | `accounts/resolve.py:39` |
| **WhatsApp Reply** | Match `From` number → `User.whatsapp_number` → load profile | `accounts/resolve.py:22` |
| **Browser Test** | JWT token → `Account.user_id` | `accounts/auth.py:94` |
| **API Request** | `current_account` dependency → `account.user_id` | All routers |

### Relay Hub Isolation
```python
# pipeline/relay.py:54
@staticmethod
def _owned_by(session, profile) -> bool:
    mine = getattr(session, "profile", None)
    if profile is None:  # .env owner
        return mine is None or mine.is_default
    if mine is None:
        return profile.is_default
    if profile.user_id and mine.user_id:
        return profile.user_id == mine.user_id
    return profile.is_default and mine.is_default
```

---

## SaaS Feature Matrix

| Feature | Single-User (`.env`) | Multi-User (DB) | Business Mode |
|---|---|---|---|
| **Voice Agent** | ✅ | ✅ | ✅ |
| **WhatsApp Relay** | ✅ | ✅ | ✅ |
| **Custom Greeting** | `.env` only | ✅ (DB) | ✅ |
| **Business Profile** | ❌ | ❌ | ✅ |
| **Knowledge Base** | ❌ | ✅ | ✅ |
| **Appointments** | ❌ | ❌ | ✅ |
| **Google Calendar** | `.env` only | ✅ (per-account) | ✅ |
| **Gmail** | `.env` only | ✅ (per-account) | ✅ |
| **Team Members** | ❌ | ✅ | ✅ |
| **Settings API** | ❌ | ✅ | ✅ |
| **Data Export/Erasure** | ❌ | ✅ (DPDP) | ✅ |
| **Audit Log** | ❌ | ✅ | ✅ |

---

## Authentication & Authorization

### JWT Token
```python
# accounts/auth.py:59
payload = {"uid": user_id, "role": role, "email": email, "exp": expiry}
token = f"{b64(payload)}.{hmac_sha256(payload)}"
```

### Roles
```python
ROLES = {"owner": 3, "admin": 2, "staff": 1}
```

| Role | Permissions |
|---|---|
| **owner** | All: settings, business, KB, team, export, erasure, audit |
| **admin** | Settings, business, KB, appointments, team (no owner actions) |
| **staff** | Read-only: KB search, appointments, call history |

### Dependency Chain
```python
# accounts/auth.py
current_account()  # Returns Account from JWT (or default owner)
    ↓
require("admin")   # Wrapper checking account.at_least("admin")
    ↓
require("owner")   # For export/erasure/team management
```

---

## Business Mode Architecture

### Activation
```python
# settings_api.py:98
ap.mode = "business"  # or "personal"
```

### Business Profile (`business_profiles` table)
- One per user (when `mode=business`)
- Contains: name, category, hours, services, fees, staff contacts
- Linked to `agent_profiles` via `user_id`

### BusinessAgent (`business/agent.py`)
- Replaces relay logic with **tool-calling receptionist**
- Tools: `check_slots`, `book`, `handoff`, `take_message`, `end_call`
- Uses RAG for FAQ answers (grounded generation)
- Falls back to tool-calling for actions

### Data Flow (Business Call)
```
Caller → STT → Language Detect
    → Looks like action? (booking, transfer, etc.)
        → Yes: Tool-calling loop (check_slots → book → handoff)
        → No:  RAG search → Grounded answer → TTS
    → If RAG abstains: Notify owner, ask caller to repeat
```

---

## Settings & Configuration

### Per-Account Settings (`agent_profiles` + `business_profiles`)
```json
{
  "owner_name": "Dr. Sharma",
  "owner_phone": "+919876500000",
  "owner_whatsapp": "+919876500000",
  "agent_name": "Riya",
  "greeting": "नमस्ते! मैं Riya हूँ...",
  "rules": "Never give medical advice",
  "mode": "business",
  "relay_enabled": true,
  "relay_timeout_s": 30,
  "tools": {"calendar": true, "faq": true, "booking": true, ...}
}
```

### Tool Permissions
```python
TOOLS = ("calendar", "gmail", "contacts", "spam_check", "transfer", "booking", "faq", "followup")
# Each tool can be enabled/disabled per account
profile.tool("booking")  # → True/False
```

---

## Usage Tracking & Limits

### Call Limits
```env
MAX_CALL_SECS=300           # Per call
CALLER_RATE_LIMIT=5         # Per caller per 10 min per account
```

### Cost Tracking (`call_costs` table)
| Metric | Unit | Rate (INR) |
|---|---|---|
| STT | seconds | ~₹0.01/sec |
| LLM | tokens | ~₹0.008/token |
| TTS | chars | ~₹0.0001/char |
| Twilio Voice | minutes | ~₹1/min |
| WhatsApp/SMS | messages | ~₹0.50/msg |

### Alert Threshold
```env
COST_ALERT_INR_PER_MIN=1.0  # Alert if call exceeds this/min
USD_TO_INR=88
```

---

## Data Privacy (DPDP Act Compliance)

### Transcript Retention
```env
TRANSCRIPT_RETENTION_DAYS=180
```
- Daily job deletes `call_turns`, `relay_messages`, `messages_taken` older than 180 days
- `accounts/retention.py:run_forever()`

### Data Export
```python
GET /api/account/export  # Owner only
# Returns ALL user data across ALL tables as JSON
```

### Data Erasure
```python
DELETE /api/account {"confirm": "DELETE"}  # Owner only
# Cascades: deletes ALL user data, resets to fresh .env owner
```

### Audit Log
- Every significant action logged: `settings_changed`, `kb_uploaded`, `appointment_created`, `team_member_added`, `data_exported`
- `audit_log` table with `actor`, `action`, `details`, `timestamp`

---

## Provisioning Workflow

```mermaid
flowchart TD
    Start([User Signs Up]) --> OTP[Email OTP Verification]
    OTP --> CreateUser[Create User Row]
    CreateUser --> CreateProfile[Create AgentProfile (defaults)]
    CreateProfile --> Login[JWT Token Issued]
    Login --> Dashboard[Access Dashboard]
    
    Dashboard --> BusinessMode{Enable Business Mode?}
    BusinessMode -->|Yes| CreateBiz[Create BusinessProfile]
    BusinessMode -->|No| PersonalMode[Use Personal Mode]
    
    CreateBiz --> UploadKB[Upload KB Documents]
    UploadKB --> Ingest[RAG Ingestion Pipeline]
    Ingest --> Ready[Business Mode Ready]
    
    PersonalMode --> Settings[Configure Settings]
    Settings --> ConnectIntegrations[Connect Calendar/Gmail]
    ConnectIntegrations --> Ready
    
    Ready --> InviteTeam[Invite Team Members]
    InviteTeam --> TeamLogin[Staff Login via OTP]
    TeamLogin --> GoLive[Go Live with Voice Agent]
```

---

## Identified Gaps

| Area | Current State | Missing |
|---|---|---|
| **Signup Flow** | `ALLOW_SIGNUP=false` by default | No public signup page in frontend |
| **Billing/Subscriptions** | None | No Stripe/Payment integration |
| **Usage Quotas** | Cost tracking only | No hard limits on calls/minutes |
| **Custom Domain** | Not supported | No white-label domain mapping |
| **API Keys for Developers** | None | No developer API access |
| **Organization Branding** | None | No custom logos/colors per org |
| **Multi-language UI** | English only | Frontend i18n not implemented |
| **SSO/SAML** | Email OTP only | No enterprise auth |