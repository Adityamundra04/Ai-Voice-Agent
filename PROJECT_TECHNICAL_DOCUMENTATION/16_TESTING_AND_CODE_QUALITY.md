# Testing and Code Quality

## Test Suite Overview

| Category | Count | Coverage |
|---|---|---|
| **Unit Tests** | 30+ files | Core utilities, scheduling, parsing |
| **Integration Tests** | 10+ files | API endpoints, RAG pipeline, voice flow |
| **E2E Tests** | 5+ files | Full call simulation, WebSocket flow |
| **Total Tests** | ~200+ | Good coverage of critical paths |

---

## Test Structure

```
tests/
├── conftest.py              # Pytest fixtures (DB, clients, mocks)
├── fakes.py                 # Fake implementations for testing
├── platform.py              # Platform-specific test helpers
├── test_accounts.py         # Auth, profile, team, audit
├── test_business.py         # Business mode, appointments, KB
├── test_calendar.py         # Google Calendar integration
├── test_check_setup.py      # Config validation
├── test_config.py           # Settings loading
├── test_dashboard_api.py    # REST API endpoints
├── test_eval_harness.py     # Latency evaluation
├── test_features.py         # Feature flags
├── test_health.py           # Health endpoint
├── test_latency_report.py   # Latency statistics
├── test_llm.py              # LLM provider
├── test_metrics.py          # Cost/timing metrics
├── test_organizations.py    # Multi-tenant orgs
├── test_prompts.py          # Prompt rendering
├── test_recorder.py         # Call recording
├── test_relay.py            # WhatsApp relay hub
├── test_scheduling.py       # Hindi/English parsing
├── test_session.py          # VoiceSession core logic
├── test_stream_ws.py        # WebSocket streaming
├── test_stt.py              # STT provider
├── test_telephony.py        # Twilio integration
├── test_text.py             # Text processing
├── test_tts.py              | TTS providers
├── test_vad.py              | VAD segmenter
└── test_rag_*.py            | RAG ingestion/retrieval/generation
```

---

## Key Test Fixtures (`conftest.py`)

```python
@pytest.fixture
async def db_session():
    """Async DB session with transaction rollback."""
    async with sessionmaker() as session:
        yield session
        await session.rollback()

@pytest.fixture
def test_user(db_session):
    """Create test user with profile."""
    user = User(id="test-user", name="Test User", email="test@example.com")
    db_session.add(user)
    await db_session.commit()
    return user

@pytest.fixture
def mock_groq(monkeypatch):
    """Mock Groq API responses."""
    # Mocks STT + LLM responses

@pytest.fixture
def mock_twilio(monkeypatch):
    """Mock Twilio webhook signatures."""
```

---

## Test Categories

### 1. Unit Tests

| Test File | Focus | Key Tests |
|---|---|---|
| `test_scheduling.py` | Hindi/English parsing | `find_day`, `find_time`, `parse_booking`, `booking_problem` |
| `test_text.py` | Text utilities | `SentenceSplitter`, `clean_for_tts`, `is_probably_noise` |
| `test_vad.py` | Voice Activity Detection | Energy fallback, Silero integration |
| `test_prompts.py` | Prompt rendering | Personal/business prompts, rephrase, spam check |
| `test_config.py` | Settings validation | Required fields, defaults, computed properties |
| `test_metrics.py` | Cost/timing | `StageTimer`, `call_cost_inr`, `CallUsage` |

### 2. Integration Tests

| Test File | Focus |
|---|---|
| `test_dashboard_api.py` | All REST endpoints with auth |
| `test_session.py` | VoiceSession full flow (mocked STT/LLM/TTS) |
| `test_stream_ws.py` | WebSocket protocol (browser + phone) |
| `test_telephony.py` | PhoneBridge + Twilio media handling |
| `test_relay.py` | RelayHub message routing |
| `test_calendar.py` | Google Calendar free/busy + create |
| `test_business.py` | BusinessAgent tool-calling flow |
| `test_rag_e2e.py` | Full RAG: ingest → search → answer |

### 3. E2E / Simulation Tests

| Test File | Focus |
|---|---|
| `test_eval_harness.py` | Latency measurement (STT→LLM→TTS) |
| `test_latency_report.py` | Statistical analysis (p50/p95/p99) |
| `test_recorder.py` | Call recording + retention job |

---

## Running Tests

### All Tests
```powershell
cd backend
.\..\.venv\Scripts\Activate.ps1
pytest -v
```

### Specific Categories
```powershell
# Unit tests only
pytest tests/test_scheduling.py tests/test_text.py tests/test_vad.py -v

# Integration tests
pytest tests/test_session.py tests/test_stream_ws.py tests/test_telephony.py -v

# RAG tests
pytest tests/test_rag_*.py -v

# With coverage
pytest --cov=backend --cov-report=html
```

### Test Configuration (`pyproject.toml`)
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
asyncio_mode = "auto"
filterwarnings = ["ignore::DeprecationWarning"]
```

---

## Code Quality Tools

### Linting (Ruff)
```toml
# pyproject.toml
[tool.ruff]
line-length = 100
target-version = "py310"
extend-exclude = ["frontend", "_to_delete"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
ignore = ["E501", "B008", "B904", "B905"]
```

**Run**: `ruff check backend/`

### Formatting
```powershell
# Check formatting
ruff format --check backend/

# Auto-format
ruff format backend/
```

### Type Checking
- No mypy/pyright configured (Python 3.10+ type hints used)
- Pydantic v2 provides runtime validation

---

## Code Quality Metrics

### Cyclomatic Complexity (Estimated)
| Module | Complexity | Notes |
|---|---|---|
| `pipeline/session.py` | High (~700 lines) | Core state machine, consider splitting |
| `business/agent.py` | High (~380 lines) | Tool-calling loop, RAG integration |
| `services/rag/generation.py` | Medium | Grounded answer logic |
| `accounts/profile.py` | Medium | Profile aggregation |
| `tools/scheduling.py` | Low-Medium | Pure functions, well-tested |

### Code Duplication
| Area | Duplication | Notes |
|---|---|---|
| **Phone number normalization** | 3+ locations | `pipeline/understanding.py`, `accounts/resolve.py`, `routes/settings_api.py` |
| **BM25 search** | 2 implementations | `business/bm25.py` + `services/rag/retrieval.py` (legacy compat) |
| **Chunking logic** | 2 versions | `business/kb.py:chunk()` + `services/rag/chunking/page_aware.py` |
| **TTS Providers** | 3 classes | Edge/Google/OpenAI with shared interface |

---

## Dead Code / Unused Code

| Code | Location | Reason |
|---|---|---|
| `Bookings` table | `db/models.py:170` | Legacy, replaced by `Appointments` |
| `server.js` reference | `README.md` | Old Express backend, not in codebase |
| `original.css` | Root | Legacy styling, not imported |
| `data/menu.json`, `data/orders.json` | Root | Legacy website data |
| `eval/latency_report.py` | `eval/` | Standalone, not integrated |
| `deploy/web.Dockerfile` | `deploy/` | Frontend Dockerfile, not used in compose |

---

## Technical Debt

### High Priority
| Issue | Location | Impact |
|---|---|---|
| **VoiceSession monolith** | `pipeline/session.py` (708 lines) | Hard to test, modify; consider splitting into `CallHandler`, `SpeechProcessor`, `ResponseGenerator` |
| **BusinessAgent monolith** | `business/agent.py` (379 lines) | Tool-calling + RAG + state machine mixed |
| **No HNSW index** | Migration 0004 commented | Vector search O(n) in Python |
| **BM25 cache invalidation** | `business/bm25.py:60` | Only on explicit call or 10min TTL |

### Medium Priority
| Issue | Location |
|---|---|
| **Duplicate chunking logic** | `business/kb.py` vs `services/rag/chunking/` |
| **Legacy `bookings` table** | Keep for migration, mark deprecated |
| **No request ID propagation** | Across all services |
| **Hardcoded `DEMO_USER_ID`** | `frontend/src/components/KnowledgeBase.tsx:4` |
| **No API versioning** | All routes at root level |

### Low Priority
| Issue | Location |
|---|---|
| **`original.css` unused** | Root |
| **`data/*.json` unused** | Root |
| **`eval/` not integrated** | Separate from test suite |
| **Exotel webhook missing** | `routes/telephony.py` |

---

## Missing Tests

| Area | Needed Tests |
|---|---|
| **Frontend Components** | No Jest/React Testing Library tests |
| **WebSocket Edge Cases** | Reconnection, backpressure, large messages |
| **Multi-user Isolation** | Concurrent users, cross-tenant access attempts |
| **Failure Scenarios** | Groq API down, Twilio webhook timeout, DB connection loss |
| **Load Testing** | Concurrent calls, memory usage |
| **Security Tests** | SQL injection, XSS, auth bypass attempts |
| **Accessibility** | Frontend a11y (axe-core) |

---

## CI/CD Pipeline (Recommended)

```yaml
# .github/workflows/ci.yml (not present, recommended)
name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: pgvector/pgvector:pg16
        env: {POSTGRES_USER: voice, POSTGRES_PASSWORD: voice, POSTGRES_DB: voice_agent}
        ports: [5432:5432]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.11'}
      - run: pip install -r requirements.txt
      - run: cd backend && alembic upgrade head
      - run: pytest --cov=backend --cov-fail-under=80
      - run: ruff check backend/
      - run: ruff format --check backend/
  
  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: '20'}
      - run: cd frontend && npm ci
      - run: cd frontend && npm run build
      - run: cd frontend && npx tsc --noEmit
```

---

## Code Quality Gates (Recommended)

| Gate | Threshold |
|---|---|
| **Test Coverage** | ≥ 80% (critical paths 100%) |
| **Linting** | Zero errors, zero warnings |
| **Type Checking** | Zero errors (when mypy added) |
| **Complexity** | No function > 50 lines, no file > 500 lines |
| **Duplication** | < 5% (excluding generated/test code) |
| **Security** | Zero high/critical vulnerabilities (pip-audit) |