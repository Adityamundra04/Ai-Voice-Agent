# Security Audit

## Executive Summary

This audit covers the codebase as of the current implementation. The application implements several security best practices but has areas needing improvement for production deployment.

---

## Authentication & Authorization

### ✅ Implemented
| Control | Implementation | Location |
|---|---|---|
| **JWT Tokens** | HMAC-SHA256 signed, 30-day expiry | `accounts/auth.py:43` |
| **Role-Based Access** | owner(3) > admin(2) > staff(1) | `accounts/auth.py:21` |
| **Token Refresh** | Auto-refresh 5min before expiry | `frontend/src/context/AuthContext.jsx:71` |
| **Default Owner Fallback** | Works without DB for single-user | `accounts/auth.py:88` |
| **Per-Request User Context** | `current_account` dependency | All routers |

### ⚠️ Issues
| Issue | Severity | Location | Recommendation |
|---|---|---|---|
| **No API Rate Limiting** | High | All routers | Add `slowapi` or similar for request throttling |
| **JWT No Revocation** | Medium | `accounts/auth.py` | Implement token blacklist for logout |
| **Weak Password Policy** | Medium | N/A | No password auth (only OTP/admin password) |
| **No MFA** | Medium | N/A | Consider TOTP for admin accounts |
| **Token in Query String** | Low | `stream.py:28` | WS token in URL (logged); use header instead |

---

## Input Validation

### ✅ Implemented
| Control | Implementation |
|---|---|
| **Pydantic Models** | All API endpoints use typed request models |
| **Phone Normalization** | E.164 format enforced (`pipeline/understanding.py:39`) |
| **File Upload Validation** | Type + size (10MB) checked | `routes/business.py:212` |
| **SQL Injection Prevention** | SQLAlchemy ORM (parameterized) |
| **XSS Prevention** | React auto-escapes, no `dangerouslySetInnerHTML` |

### ⚠️ Issues
| Issue | Severity | Location |
|---|---|---|
| **No Request Size Limit** | Medium | FastAPI default (no limit) |
| **Path Traversal in File Path** | Low | `kb_uploads/` uses UUID prefix |
| **No Content Security Policy** | Low | Frontend headers |

---

## Secrets Management

### ✅ Implemented
| Secret | Storage | Rotation |
|---|---|---|
| **GROQ_API_KEY** | `.env` (gitignored) | Manual |
| **TWILIO_AUTH_TOKEN** | `.env` | Manual |
| **SECRET_KEY** | `.env` | Manual (invalidates all tokens) |
| **ENCRYPTION_KEY** | `.env` (or SECRET_KEY) | Manual |
| **Gmail App Password** | DB encrypted (Fernet) | Per-account |
| **Google Service Account** | `service-account.json` (file) | Manual |

### ⚠️ Issues
| Issue | Severity | Recommendation |
|---|---|---|
| **No Secret Scanning** | High | Add `truffleHog`/`git-secrets` to CI |
| **Service Account in Repo** | Critical | `service-account.json` should be in `.gitignore` (verify!) |
| **No Vault/Key Management** | Medium | Consider HashiCorp Vault or AWS Secrets Manager |
| **Fernet Key = SECRET_KEY** | Medium | Use separate `ENCRYPTION_KEY` |

### Encryption Details (`accounts/crypto.py`)
```python
def _fernet() -> Fernet:
    secret = settings.ENCRYPTION_KEY or settings.SECRET_KEY
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))
```
- **Algorithm**: AES-128-CBC + HMAC-SHA256 (Fernet)
- **Key Derivation**: SHA-256 of secret → URL-safe base64
- **Used For**: Gmail app passwords in `integrations.encrypted_tokens`

---

## Webhook Security

### Twilio Signature Validation
```python
# routes/webhooks.py:28
def twilio_signature(auth_token, url, params):
    data = url + "".join(name + params[name] for name in sorted(params))
    digest = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()
```
- **Algorithm**: HMAC-SHA1 (Twilio spec)
- **Validated On**: Incoming call webhook + WhatsApp reply webhook
- **Public URL Handling**: Uses `PUBLIC_BASE_URL` behind proxy

### ⚠️ Gaps
| Gap | Risk |
|---|---|
| **No Replay Protection** | Webhook timestamps not validated |
| **No Idempotency Keys** | Duplicate webhook processing possible |
| **Exotel Webhook Missing** | If enabled, no signature validation |

---

## Data Protection

### ✅ Implemented
| Control | Implementation |
|---|---|
| **Tenant Isolation** | `user_id` on all tables, filtered in all queries |
| **DPDP Compliance** | Auto-delete transcripts >180 days (`accounts/retention.py`) |
| **Data Export** | `GET /api/account/export` (owner only) |
| **Data Erasure** | `DELETE /api/account` with confirmation (owner only) |
| **Audit Logging** | All sensitive actions logged (`audit_log` table) |
| **PII Minimization** | Only necessary data stored (phone, name, email) |

### ⚠️ Gaps
| Gap | Risk |
|---|---|
| **No Encryption at Rest** | PostgreSQL data unencrypted (rely on disk encryption) |
| **No Field-Level Encryption** | Phone/email stored plaintext |
| **Call Recordings Not Implemented** | `recording_url` column exists but unused |
| **No Data Processing Agreement** | Legal docs missing for DPDP |

---

## Network Security

### ✅ Implemented
| Control | Implementation |
|---|---|
| **CORS Restricted** | Specific origins + localhost regex (`main.py:58`) |
| **HTTPS in Production** | Caddy auto-TLS (Let's Encrypt) |
| **WebSocket Origin Check** | Token-based auth (`stream.py:32`) |
| **Proxy Headers** | `--proxy-headers --forwarded-allow-ips "*"` |

### ⚠️ Gaps
| Gap | Risk |
|---|---|
| **No Rate Limiting on WS** | Potential DoS via connection flood |
| **CORS Allows All Localhost Ports** | Dev convenience, review for prod |
| **No HSTS Preload** | Caddy handles HSTS but not preload list |

---

## Dependency Security

### Python Dependencies (`requirements.txt`)
| Package | Version | Known Issues |
|---|---|---|
| `fastapi` | 0.115.0 | Check for CVEs |
| `uvicorn` | 0.30+ | |
| `sqlalchemy` | 2.0.30 | |
| `asyncpg` | 0.29+ | |
| `groq` | 0.9+ | |
| `onnxruntime` | 1.17+ | |
| `cryptography` | 42+ | |
| `pypdf` | 5.1+ | |
| `python-docx` | - | |
| `openpyxl` | - | |
| `edge-tts` | 7.2.8 | |
| `sentence-transformers` | - | Via extra |
| `pgvector` | - | Via SQLAlchemy |

### Node Dependencies (`frontend/package.json`)
| Package | Version |
|---|---|
| `react` | 18.3.1 |
| `vite` | 5.2.0 |
| `three` | 0.162.0 |
| `@react-three/fiber` | 8.15.16 |
| `framer-motion` | 11.0.25 |
| `gsap` | 3.12.5 |

### Recommendations
- Run `pip-audit` / `npm audit` regularly
- Pin exact versions in production
- Use `pip-tools` / `npm ci` for reproducible builds

---

## Container Security

### Dockerfile (`Dockerfile`)
```dockerfile
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini ./
COPY backend ./backend
COPY eval ./eval
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
```

### ✅ Good Practices
- Slim base image
- No cache in pip install
- Non-root user (default in python:slim)
- Read-only filesystem not enforced (consider adding)

### ⚠️ Improvements
| Improvement | Priority |
|---|---|
| Add non-root USER | Medium |
| Multi-stage build | Low |
| Scan with Trivy/Grype | High |
| Read-only root filesystem | Medium |

---

## Security Headers (Production)

### Caddy Automatic Headers
```caddyfile
header {
    Strict-Transport-Security "max-age=31536000"
    X-Content-Type-Options "nosniff"
    X-Frame-Options "DENY"
    Referrer-Policy "strict-origin-when-cross-origin"
}
```

### Missing Headers
| Header | Purpose |
|---|---|
| `Content-Security-Policy` | Prevent XSS |
| `Permissions-Policy` | Control browser features |
| `Cross-Origin-Embedder-Policy` | COEP/COOP for isolation |

---

## Incident Response

### Current Capabilities
| Capability | Status |
|---|---|
| **Audit Trail** | ✅ Complete (`audit_log` table) |
| **Data Export** | ✅ `GET /api/account/export` |
| **Data Deletion** | ✅ `DELETE /api/account` |
| **Log Aggregation** | ❌ No centralized logging |
| **Alerting** | ❌ No alerting on errors/anomalies |
| **Forensics** | ❌ No request IDs, no structured logs |

### Recommended Additions
1. **Structured JSON Logging** with request IDs
2. **Centralized Log Aggregation** (Loki, ELK, Datadog)
3. **Error Alerting** (Sentry, PagerDuty)
4. **Security Incident Runbook**

---

## Compliance Checklist (DPDP Act 2023)

| Requirement | Status | Evidence |
|---|---|---|
| **Consent for Data Processing** | ⚠️ Partial | Implied by call initiation |
| **Purpose Limitation** | ✅ | Voice agent + relay only |
| **Data Minimization** | ✅ | Only necessary fields |
| **Storage Limitation** | ✅ | 180-day auto-delete |
| **Data Subject Rights** | ✅ | Export + Erasure APIs |
| **Security Safeguards** | ⚠️ Partial | Encryption at rest missing |
| **Breach Notification** | ❌ | No process defined |
| **Data Processing Agreement** | ❌ | Not created |
| **DPO Appointment** | ❌ | Not applicable (small org) |

---

## Priority Remediation

| Priority | Issue | Effort |
|---|---|---|
| **Critical** | Verify `service-account.json` in `.gitignore` | 5 min |
| **Critical** | Add API rate limiting | 2 hours |
| **High** | Structured logging with request IDs | 4 hours |
| **High** | Centralized log aggregation | 8 hours |
| **High** | Error alerting (Sentry) | 4 hours |
| **Medium** | Separate `ENCRYPTION_KEY` from `SECRET_KEY` | 1 hour |
| **Medium** | Content Security Policy | 2 hours |
| **Medium** | WebSocket rate limiting | 2 hours |
| **Low** | HSTS preload submission | 1 hour |
| **Low** | Container security hardening | 4 hours |