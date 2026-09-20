
from fastapi import FastAPI

app = FastAPI(
    title="AI Voice Agent",
    description="Local prototype for an AI customer-support voice agent",
    version="0.1.0",
)


@app.get("/")
async def root():
    return {
        "message": "AI Voice Agent API is running"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy"
    }