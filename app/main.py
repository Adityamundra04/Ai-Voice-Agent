from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.services.transcription import transcribe_audio

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="AI Voice Agent",
    description="Local prototype for an AI customer-support voice agent",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health_check():
    return {
        "status": "healthy"
    }


@app.post("/echo")
async def echo_audio(request: Request):
    content_type = request.headers.get("content-type") or "audio/webm"
    audio_bytes = await request.body()

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is missing or empty.")

    return Response(content=audio_bytes, media_type=content_type)


@app.post("/transcribe")
async def transcribe(request: Request):
    audio_bytes = await request.body()

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is missing or empty.")

    try:
        result = transcribe_audio(audio_bytes)
        return {
            "status": "success",
            "text": result["text"],
            "language": result["language"],
            "language_probability": result["language_probability"],
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(exc)}")
