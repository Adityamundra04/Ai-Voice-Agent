import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.accounts.retention import run_forever as run_retention
from backend.config import settings
from backend.db.base import dispose_engine
from backend.db.recorder import recorder
from backend.routes.account import router as account_router
from backend.routes.admin import router as admin_router
from backend.routes.business import router as business_router
from backend.routes.calls import router as calls_router
from backend.routes.contacts import router as contacts_router
from backend.routes.health import router as health_router
from backend.routes.integrations import router as integrations_router
from backend.routes.metrics import router as metrics_router
from backend.routes.settings_api import router as settings_router
from backend.routes.stream import router as stream_router
from backend.routes.telephony import router as telephony_router
from backend.routes.webhooks import router as webhooks_router
from backend.services.llm import close_http_client

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ai_voice_agent")

@asynccontextmanager
async def lifespan(_: FastAPI):
    missing = settings.missing_for_startup()
    if missing:
        logger.warning("Missing settings in .env: %s (see .env.example)", ", ".join(missing))
    logger.info("Agent %s for %s | LLM %s | TTS %s", settings.AGENT_NAME,
                settings.OWNER_NAME, settings.LLM_MODEL, settings.TTS_PROVIDER)
    await recorder.start()
    retention = asyncio.create_task(run_retention())  # deletes old transcripts daily (DPDP)
    yield
    retention.cancel()
    await recorder.stop()
    await dispose_engine()
    await close_http_client()


app = FastAPI(
    title="AI Voice Call Agent API",
    description="Hindi/English voice call agent with live WhatsApp relay",
    version="0.3.0",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # Allow any localhost/127.0.0.1 dev port (Vite picks a free port automatically)
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Structured Error Handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": exc.detail,
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request parameters.",
                "details": exc.errors(),
            }
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled server error: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred on the server.",
            }
        },
    )


# Register routers
app.include_router(health_router)
app.include_router(stream_router)
app.include_router(telephony_router)
app.include_router(webhooks_router)
app.include_router(calls_router)
app.include_router(contacts_router)
app.include_router(settings_router)
app.include_router(integrations_router)
app.include_router(metrics_router)
app.include_router(account_router)
app.include_router(business_router)
app.include_router(admin_router)


@app.get("/")
async def root():
    return {
        "name": "AI Voice Agent API",
        "status": "online",
        "docs_url": "/docs",
    }
