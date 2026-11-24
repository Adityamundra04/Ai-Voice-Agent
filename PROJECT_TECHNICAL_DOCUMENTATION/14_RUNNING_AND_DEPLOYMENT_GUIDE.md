# Running and Deployment Guide

## Prerequisites

### System Requirements
| Component | Version | Notes |
|---|---|---|
| **Python** | 3.10+ | Required for `asyncpg`, `pydantic-settings` |
| **Node.js** | 18+ | For frontend build |
| **PostgreSQL** | 16 | With `pgvector` extension |
| **Docker** | 24+ | For containerized deployment |
| **Caddy** | 2.7+ | Production reverse proxy |

### External Accounts Needed
| Service | Purpose | Required |
|---|---|---|
| **Groq** | STT + LLM API | ✅ Yes |
| **Twilio** | Phone + WhatsApp | ✅ Yes (for voice features) |
| **Google Cloud** | Calendar + optional TTS | ⚠️ Optional |
| **Gmail** | Email search/send | ⚠️ Optional |

---

## Local Development Setup (Windows PowerShell)

### 1. Clone & Configure
```powershell
cd C:\Users\mundr\OneDrive\Documents\ai-voice-agent

# Copy environment template
Copy-Item .env.example .env

# Edit .env with your keys (required: GROQ_API_KEY, SECRET_KEY)
notepad .env
```

### 2. Start Database
```powershell
# Start PostgreSQL with pgvector on port 5433
docker compose up -d db

# Verify database is ready
docker compose logs db
# Should show: "database system is ready to accept connections"
```

### 3. Run Migrations
```powershell
# Create virtual environment (first time)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run Alembic migrations
cd backend
alembic upgrade head
cd ..

# Verify tables created
docker exec -it ai-voice-agent-db-1 psql -U voice -d voice_agent -c "\dt"
```

### 4. Start Backend
```powershell
# Terminal 1: Backend
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload --proxy-headers --forwarded-allow-ips "*"

# Verify: http://localhost:8000/health → {"status":"healthy"}
# API Docs: http://localhost:8000/docs
```

### 5. Start Frontend
```powershell
# Terminal 2: Frontend
cd frontend
npm install
npm run dev

# Verify: http://localhost:5173
# Opens landing page with 3D hero
```

### 6. Test Voice Agent
1. Open http://localhost:5173/app/ptt (Push-to-Talk)
2. Click "Start call", speak, click "Stop call"
3. Check backend logs for STT/LLM/TTS latency

### 7. Configure Twilio (for real calls)
```powershell
# In .env, add:
TWILIO_ACCOUNT_SID=ACxxx
TWILIO_AUTH_TOKEN=xxx
TWILIO_PHONE_NUMBER=+15551234567
OWNER_WHATSAPP=+919876543210
PUBLIC_BASE_URL=https://your-ngrok-url.ngrok-free.app

# Start ngrok (separate terminal)
ngrok http 8000

# Configure Twilio Console:
# Phone Number → Voice → A Call Comes In → Webhook: https://xxx.ngrok-free.app/telephony/twilio/incoming
# Messaging → WhatsApp → Sandbox → When a message comes in → https://xxx.ngrok-free.app/webhooks/twilio-whatsapp
```

---

## Production Deployment

### Architecture
```
Internet → Caddy (HTTPS, :443) → Backend (:8000) + Frontend (static)
                    ↓
              PostgreSQL (:5432)
```

### 1. Prepare Production Config
```powershell
# Copy production env template
cp .env.example .env.prod

# Edit with production values:
# - Strong SECRET_KEY (32+ chars)
# - Strong POSTGRES_PASSWORD
# - DOMAIN=yourdomain.com
# - PUBLIC_BASE_URL=https://yourdomain.com
# - All API keys
```

### 2. Build & Deploy with Docker Compose
```powershell
# Build and start all services
docker compose -f docker-compose.prod.yml up -d --build

# Services started:
# - db: PostgreSQL + pgvector
# - backend: FastAPI (port 8000 internal)
# - caddy: Reverse proxy (ports 80/443)

# Check logs
docker compose -f docker-compose.prod.yml logs -f backend
docker compose -f docker-compose.prod.yml logs -f caddy
```

### 3. Run Migrations (Production)
```powershell
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

### 4. Verify Deployment
```powershell
# Health check
curl https://yourdomain.com/health

# Frontend
open https://yourdomain.com

# API Docs (if enabled)
open https://yourdomain.com/docs
```

### 5. Caddy Configuration (`deploy/Caddyfile`)
```caddyfile
yourdomain.com {
    # Frontend static files
    root * /app/frontend/dist
    try_files {path} /index.html
    file_server
    
    # Backend API
    handle_path /api/* {
        reverse_proxy backend:8000
    }
    
    # WebSocket for live calls
    handle_path /ws/* {
        reverse_proxy backend:8000
    }
    
    # Twilio webhooks
    handle_path /telephony/* {
        reverse_proxy backend:8000
    }
    handle_path /webhooks/* {
        reverse_proxy backend:8000
    }
    
    # Security headers
    header {
        Strict-Transport-Security "max-age=31536000"
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "strict-origin-when-cross-origin"
    }
}
```

---

## Service Management

### Startup Order
1. **Database** (PostgreSQL) - must be healthy first
2. **Backend** - depends on DB
3. **Frontend** (dev) or **Caddy** (prod) - depends on Backend

### Health Checks
| Service | Check Command |
|---|---|
| **Database** | `docker exec <container> pg_isready -U voice -d voice_agent` |
| **Backend** | `curl http://localhost:8000/health` |
| **Frontend** | `curl http://localhost:5173` (dev) or `curl https://domain.com` (prod) |

### Common Commands
```powershell
# View logs
docker compose logs -f backend
docker compose logs -f db

# Restart services
docker compose restart backend
docker compose restart db

# Stop all
docker compose down

# Stop + remove volumes (DESTROYS DATA)
docker compose down -v

# Backup database
docker exec <db_container> pg_dump -U voice voice_agent > backup.sql

# Restore database
cat backup.sql | docker exec -i <db_container> psql -U voice -d voice_agent
```

---

## Environment Variables Reference

### Required (Backend Won't Start Without)
| Variable | Description | Example |
|---|---|---|
| `GROQ_API_KEY` | Groq API key for STT+LLM | `gsk_xxx` |
| `SECRET_KEY` | JWT signing key (32+ chars) | `openssl rand -base64 32` |

### Required for Voice Features
| Variable | Description | Example |
|---|---|---|
| `TWILIO_ACCOUNT_SID` | Twilio Account SID | `ACxxx` |
| `TWILIO_AUTH_TOKEN` | Twilio Auth Token | `xxx` |
| `TWILIO_PHONE_NUMBER` | Your Twilio phone number | `+15551234567` |
| `OWNER_WHATSAPP` | Your WhatsApp (E.164) | `+919876543210` |
| `PUBLIC_BASE_URL` | Public HTTPS URL (ngrok/domain) | `https://xxx.ngrok-free.app` |

### Optional Features
| Variable | Feature | Default |
|---|---|---|
| `GOOGLE_SERVICE_ACCOUNT_FILE` | Calendar + Google TTS | `service-account.json` |
| `GOOGLE_CALENDAR_ID` | Calendar ID (your Gmail) | - |
| `GMAIL_ADDRESS` | Gmail for search/send | - |
| `GMAIL_APP_PASSWORD` | Gmail App Password | - |
| `TTS_PROVIDER` | `edge` \| `google` \| `openai` | `edge` |
| `LLM_MODEL` | Groq model | `openai/gpt-oss-20b` |
| `VAD_MODEL_PATH` | Silero ONNX path | `backend/pipeline/models/silero_vad.onnx` |

### Database
| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | AsyncPG connection string | `postgresql+asyncpg://voice:voice@127.0.0.1:5433/voice_agent` |

### Multi-User
| Variable | Description | Default |
|---|---|---|
| `ALLOW_SIGNUP` | Allow email OTP signup | `false` |
| `AUTH_TOKEN_DAYS` | JWT expiry | `30` |
| `OTP_EMAIL_FROM` | Email sender for OTP | `GMAIL_ADDRESS` |

### Business/KB
| Variable | Description | Default |
|---|---|---|
| `KB_MAX_UPLOAD_MB` | Max upload size | `10` |
| `KB_CHUNK_SIZE` | Chunk size (chars) | `800` |
| `KB_CHUNK_OVERLAP` | Chunk overlap | `100` |
| `KB_TOP_K` | Retrieval top-k | `4` |

### Limits & Privacy
| Variable | Description | Default |
|---|---|---|
| `MAX_CALL_SECS` | Max call duration | `300` |
| `CALLER_RATE_LIMIT` | Calls per 10min per number | `5` |
| `TRANSCRIPT_RETENTION_DAYS` | Auto-delete old transcripts | `180` |
| `COST_ALERT_INR_PER_MIN` | Cost alert threshold | `1.0` |
| `USD_TO_INR` | Currency conversion | `88` |

---

## Troubleshooting

### Backend Won't Start
| Error | Cause | Fix |
|---|---|---|
| `Missing settings: GROQ_API_KEY, SECRET_KEY` | `.env` not configured | Copy `.env.example` → `.env`, fill required keys |
| `Database not connected` | PostgreSQL not running | `docker compose up -d db` |
| `alembic: command not found` | Not in venv | `.\.venv\Scripts\Activate.ps1` |
| `pgvector extension not found` | Wrong PG image | Use `pgvector/pgvector:pg16` |

### Frontend Issues
| Error | Cause | Fix |
|---|---|---|
| `Cannot connect to backend` | Backend not running | Start `uvicorn backend.main:app --port 8000` |
| `WebSocket connection failed` | Wrong WS URL | Check `VITE_BACKEND_URL` or same-origin |
| `Microphone permission denied` | Browser settings | Allow mic in browser site settings |
| `Three.js not loading` | Missing deps | `cd frontend && npm install` |

### Twilio/Voice Issues
| Error | Cause | Fix |
|---|---|---|
| `403 on webhook` | Invalid signature | Check `PUBLIC_BASE_URL` matches Twilio webhook URL |
| `Call connects but no audio` | Media stream failed | Check firewall, `PUBLIC_BASE_URL` is HTTPS/WSS |
| `WhatsApp reply not working` | Sandbox expired | Re-send "join {code}" to +14155238886 |
| `Transfer fails` | No phone number | Set `OWNER_PHONE` in `.env` |

### Database Issues
| Error | Cause | Fix |
|---|---|---|
| `relation "kb_chunks" does not exist` | Migrations not run | `alembic upgrade head` |
| `vector type not found` | pgvector not enabled | `CREATE EXTENSION vector;` in migration 0004 |
| `duplicate key value violates unique constraint` | Re-uploading same PDF | Document already ingested (content_hash) |

---

## Monitoring & Maintenance

### Log Locations
| Environment | Logs |
|---|---|
| **Dev** | Console output (uvicorn + npm) |
| **Docker** | `docker compose logs -f backend` |
| **Production** | Caddy logs + Backend structured logs |

### Key Metrics to Watch
| Metric | Healthy Range | Alert If |
|---|---|---|
| **STT Latency** | < 500ms | > 2s |
| **LLM TTFT** | < 800ms | > 3s |
| **TTS Latency** | < 300ms | > 1s |
| **First Audio** | < 1000ms | > 3s |
| **Error Rate** | < 1% | > 5% |
| **Cost/Call** | < ₹10 | > ₹50 |

### Routine Maintenance
```powershell
# Weekly: Check disk space
df -h

# Monthly: Rotate logs (handled by Docker)
# Quarterly: Update dependencies
pip install --upgrade -r requirements.txt
cd frontend && npm update

# Yearly: Rotate SECRET_KEY (invalidates all tokens)
# Generate new: python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

## SSL/TLS Certificates

### Development (ngrok)
- Automatic HTTPS via ngrok
- No cert management needed

### Production (Caddy)
- **Automatic**: Caddy provisions Let's Encrypt certs
- **Requirements**: 
  - `DOMAIN` in `.env` points to server IP (A record)
  - Ports 80/443 open on firewall
  - Caddyfile has `yourdomain.com { ... }`

---

## Scaling Considerations

| Component | Current Limit | Scaling Approach |
|---|---|---|
| **Backend** | Single process | Run multiple replicas behind Caddy |
| **Database** | Single PG instance | Read replicas, connection pooling |
| **Vector Search** | In-memory (O(n)) | Add HNSW index, consider pgvector cloud |
| **BM25** | Per-user cache | Redis for distributed cache |
| **TTS/STT/LLM** | External APIs | Groq handles scaling |
| **WebSocket** | Single server | Sticky sessions or Redis pub/sub |

---

## Backup Strategy

| Data | Frequency | Method |
|---|---|---|
| **PostgreSQL** | Daily | `pg_dump` → S3/Blob storage |
| **KB Uploads** | On upload | File sync to object storage |
| **Config** | On change | Git (`.env.example`, `docker-compose.yml`) |
| **Service Account** | Once | Secure backup of `service-account.json` |