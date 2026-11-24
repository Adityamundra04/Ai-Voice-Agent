# Technical Debt and Missing Features

## Technical Debt Inventory

### Critical (Production Blockers)

| ID | Issue | Location | Impact | Effort |
|---|---|---|---|---|
| TD-001 | **No HNSW vector index** | Migration `0004` commented | Vector search O(n) in Python, fails at scale | 1 day |
| TD-002 | **No API rate limiting** | All routers | DoS vulnerability, Groq quota exhaustion | 2 days |
| TD-003 | **VoiceSession monolith** | `pipeline/session.py` (708 lines) | Untestable, unmaintainable, bug risk | 5 days |
| TD-004 | **BusinessAgent monolith** | `business/agent.py` (379 lines) | Tool-calling + RAG + state machine mixed | 3 days |
| TD-005 | **In-memory rate limiting** | `accounts/limits.py` | Resets on restart, not distributed | 2 days |
| TD-006 | **No structured logging** | All services | Debugging production issues impossible | 3 days |
| TD-007 | **No request ID propagation** | Across services | Cannot trace requests end-to-end | 2 days |

### High (Architecture)

| ID | Issue | Location | Impact |
|---|---|---|---|
| TD-008 | **Duplicate chunking logic** | `business/kb.py` vs `services/rag/chunking/` | Inconsistent behavior, maintenance burden |
| TD-009 | **BM25 cache invalidation** | `business/bm25.py:60` | Stale search results after upload |
| TD-010 | **Legacy `bookings` table** | `db/models.py:170` | Confusion with `appointments` |
| TD-011 | **Hardcoded `DEMO_USER_ID`** | `frontend/src/components/KnowledgeBase.tsx:4` | KB only works for demo user |
| TD-012 | **No WebSocket heartbeat** | `stream.py`, `telephony.py` | Long connections drop silently |
| TD-013 | **Exotel webhook missing** | `routes/telephony.py` | Alternative telephony unsupported |
| TD-014 | **Call recording not implemented** | `calls.recording_url` column unused | No audio archive for compliance |

### Medium (Code Quality)

| ID | Issue | Location |
|---|---|---|
| TD-015 | **Phone normalization in 3+ places** | `understanding.py`, `resolve.py`, `settings_api.py` |
| TD-016 | **Two BM25 implementations** | `business/bm25.py` + `services/rag/retrieval.py` |
| TD-017 | **No API versioning** | All routes at root level |
| TD-018 | **Frontend no tests** | `frontend/` - zero test files |
| TD-019 | **Large Three.js bundle** | `Hero3D.tsx` - slow mobile load |
| TD-020 | **No error boundary** | Frontend root - crashes entire app |
| TD-021 | **TypeScript not strict** | `tsconfig.json` - `any` types allowed |
| TD-022 | **Legacy REST voice API** | `voiceApi.js` + `App.jsx` duplicate WS |
| TD-023 | **No CSP headers** | Frontend security |
| TD-024 | **Service account in repo risk** | `service-account.json` must be gitignored |

### Low (Nice to Have)

| ID | Issue | Location |
|---|---|---|
| TD-025 | `original.css` unused | Root |
| TD-026 | `data/menu.json`, `data/orders.json` unused | Root |
| TD-027 | `eval/` not integrated with tests | `eval/` |
| TD-028 | `deploy/web.Dockerfile` not used | `deploy/` |
| TD-029 | README references old `server.js` | `README.md` |
| TD-030 | No CI/CD pipeline | Missing `.github/workflows/` |

---

## Missing Features by Category

### Voice & Telephony

| Feature | Status | Notes |
|---|---|---|
| **Call Recording** | ❌ | `recording_url` column exists, no implementation |
| **Exotel Support** | ⚠️ Partial | Bridge exists, webhook missing |
| **Multi-party Conference** | ❌ | Not designed |
| **Warm Transfer** | ⚠️ | Blind transfer only (Twilio `<Dial>`) |
| **Voicemail** | ❌ | Message taking only via relay |
| **Call Queue** | ❌ | No hold music/queue position |
| **IVR Menu** | ❌ | No DTMF handling |
| **SIP Trunking** | ❌ | Twilio only |
| **Outbound Calling** | ❌ | Inbound only |

### RAG & Knowledge Base

| Feature | Status | Notes |
|---|---|---|
| **HNSW Vector Index** | ❌ | Migration commented, critical for scale |
| **Cross-encoder Reranking** | ❌ | Would improve precision |
| **Query Expansion** | ❌ | Hindi/English synonyms |
| **Multi-modal (Images/Tables)** | ⚠️ Partial | Tables extracted, not indexed separately |
| **Document Versioning** | ❌ | Reprocess replaces, no history |
| **Batch Upload** | ❌ | Single file only |
| **KB Search UI** | ⚠️ | Only RAG answer, no chunk browser |
| **Semantic Deduplication** | ❌ | Only exact content_hash |
| **Auto-tagging/Classification** | ❌ | Manual only |
| **Incremental Updates** | ❌ | Full reprocess only |

### Business Features

| Feature | Status | Notes |
|---|---|---|
| **Recurring Appointments** | ❌ | Single only |
| **Resource/Room Booking** | ❌ | Single slot_capacity |
| **Waitlist** | ❌ | No queue for full slots |
| **Payment Integration** | ❌ | No Stripe/Razorpay |
| **Invoice Generation** | ❌ | No billing |
| **Customer Portal** | ❌ | No self-service booking |
| **Multi-location** | ❌ | Single address per business |
| **Staff Schedules** | ❌ | Single calendar per business |
| **Custom Forms** | ❌ | Fixed appointment fields |
| **Analytics/Reporting** | ⚠️ | Metrics API exists, no UI |

### Multi-tenant / SaaS

| Feature | Status | Notes |
|---|---|---|
| **Public Signup Page** | ❌ | `ALLOW_SIGNUP=false`, no UI |
| **Subscription/Billing** | ❌ | No Stripe/Paddle |
| **Usage Quotas** | ❌ | Cost tracking only, no limits |
| **Custom Domain** | ❌ | No white-label |
| **API Keys for Developers** | ❌ | No developer platform |
| **SSO/SAML/OIDC** | ❌ | Email OTP only |
| **Organization Branding** | ❌ | No custom logos/colors |
| **Audit Log Export** | ❌ | API only, no UI |
| **Role Customization** | ❌ | Fixed owner/admin/staff |
| **Data Residency** | ❌ | Single region |

### Integrations

| Feature | Status | Notes |
|---|---|---|
| **Telegram Relay** | ❌ | Channel interface exists |
| **Slack Notifications** | ❌ | Webhook only |
| **CRM Sync** | ❌ | No HubSpot/Salesforce |
| **Email Marketing** | ❌ | No Mailchimp/SendGrid |
| **Payment Webhooks** | ❌ | No Stripe events |
| **Analytics Export** | ❌ | No BigQuery/Snowflake |

### Frontend / UX

| Feature | Status | Notes |
|---|---|---|
| **Dark Mode** | ❌ | Light theme only |
| **Mobile App** | ❌ | PWA not configured |
| **Offline Support** | ❌ | No service worker |
| **Accessibility (a11y)** | ⚠️ | Basic only |
| **Internationalization** | ❌ | English only |
| **Real-time Transcript** | ⚠️ | Turn-based, not streaming |
| **Call History Playback** | ❌ | Text only, no audio |
| **Team Collaboration UI** | ❌ | Basic team list |
| **White-label Dashboard** | ❌ | Fixed branding |

### Observability

| Feature | Status | Notes |
|---|---|---|
| **Distributed Tracing** | ❌ | No OpenTelemetry |
| **Custom Dashboards** | ❌ | Metrics API only |
| **Alerting** | ❌ | No PagerDuty/Slack alerts |
| **Log Aggregation** | ❌ | No Loki/ELK |
| **Error Tracking** | ❌ | No Sentry |
| **Business Metrics** | ❌ | No conversion funnel |
| **Cost Anomaly Detection** | ❌ | Threshold only |

---

## Feature Completeness Matrix

| Area | Complete | Partial | Missing | Total |
|---|---|---|---|---|
| **Core Voice Pipeline** | 90% | 10% | 0% | ✅ |
| **Twilio Integration** | 85% | 10% | 5% | ✅ |
| **RAG Pipeline** | 80% | 15% | 5% | ✅ |
| **Business Mode** | 75% | 20% | 5% | ✅ |
| **Multi-tenant SaaS** | 70% | 20% | 10% | ⚠️ |
| **Frontend Dashboards** | 70% | 20% | 10% | ⚠️ |
| **Integrations** | 60% | 20% | 20% | ⚠️ |
| **Observability** | 30% | 20% | 50% | ❌ |
| **Security Hardening** | 50% | 30% | 20% | ⚠️ |
| **Testing** | 60% | 20% | 20% | ⚠️ |

---

## Recommended Priority Order

### Phase 1: Production Ready (Week 1-2)
1. TD-001: Add HNSW vector index
2. TD-002: Add API rate limiting
3. TD-006: Structured logging + request IDs
4. TD-024: Verify `service-account.json` in `.gitignore`
5. TD-005: Redis-based rate limiting

### Phase 2: Architecture Cleanup (Week 3-4)
6. TD-003: Split VoiceSession into smaller classes
7. TD-004: Split BusinessAgent
8. TD-008: Unify chunking logic
8. TD-009: Improve BM25 cache invalidation
9. TD-010: Deprecate `bookings` table

### Phase 3: Scale & Reliability (Month 2)
10. TD-012: WebSocket heartbeat
11. TD-007: Request ID propagation
12. TD-014: Call recording implementation
13. TD-013: Exotel webhook

### Phase 4: Features (Ongoing)
- Missing features from tables above based on customer demand