import base64
import json
import logging
import time
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile

from backend.config import settings
from backend.models.schemas import (
    ChatRequest,
    ChatResponse,
    LatencyMetrics,
    SpeakRequest,
    VoiceProcessResponse,
)
from backend.pipeline.prompts import get_system_prompt
from backend.services.llm import get_llm_provider
from backend.services.stt import get_stt_provider
from backend.services.tts import get_tts_provider
from backend.utils.audio import validate_audio

logger = logging.getLogger("ai_voice_agent.voice")

router = APIRouter(prefix="/api/voice")


@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    """Transcribe an audio file using Groq Whisper STT."""
    audio_bytes = await file.read()
    validate_audio(audio_bytes, file.content_type)

    stt = get_stt_provider()
    try:
        transcript = await stt.transcribe(audio_bytes, filename=file.filename or "audio.webm")
        return {"transcript": transcript}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech recognition failed: {str(exc)}")


@router.post("/chat", response_model=ChatResponse)
async def chat_completion(request: ChatRequest):
    """Generate conversational AI response for message history."""
    llm = get_llm_provider()
    messages = [msg.model_dump() for msg in request.messages]

    try:
        response_text = await llm.generate(messages)
        conv_id = request.conversation_id or str(uuid.uuid4())
        return ChatResponse(response=response_text, conversation_id=conv_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"LLM generation failed: {str(exc)}")


@router.post("/speak")
async def synthesize_speech(request: SpeakRequest):
    """Synthesize text into speech audio bytes."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty.")

    tts = get_tts_provider()
    try:
        audio_bytes = await tts.synthesize(request.text, voice=request.voice)
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {str(exc)}")


@router.post("/process", response_model=VoiceProcessResponse)
async def process_voice(
    file: UploadFile = File(...),
    history: str | None = Form(None),
    conversation_id: str | None = Form(None),
):
    """
    Complete end-to-end voice pipeline:
    1. STT (Groq Whisper)
    2. LLM response generation
    3. TTS speech synthesis
    Measures individual and total latencies.
    """
    audio_bytes = await file.read()
    validate_audio(audio_bytes, file.content_type)

    conv_id = conversation_id or str(uuid.uuid4())

    # Parse conversation history if provided
    parsed_history: list[dict[str, str]] = []
    if history:
        try:
            parsed_history = json.loads(history)
        except Exception:
            parsed_history = []

    # Providers
    stt = get_stt_provider()
    llm = get_llm_provider()
    tts = get_tts_provider()

    # Step 1: STT
    t0 = time.perf_counter()
    try:
        transcript = await stt.transcribe(audio_bytes, filename=file.filename or "audio.webm")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech transcription failed: {str(exc)}")
    stt_ms = round((time.perf_counter() - t0) * 1000, 1)

    if not transcript:
        return VoiceProcessResponse(
            transcript="",
            response="I didn't catch that. Could you please repeat?",
            audio_base64="",
            conversation_id=conv_id,
            latency=LatencyMetrics(stt_ms=stt_ms, llm_ms=0, tts_ms=0, total_ms=stt_ms),
        )

    # Step 1.5: RAG Retrieval (if enabled)
    rag_ms = 0.0
    if settings.RAG_ENABLED:
        t_rag = time.perf_counter()
        try:
            # Imported here so the heavy RAG packages are only needed when RAG is on
            from backend.services.rag import build_rag_messages

            messages = build_rag_messages(transcript, parsed_history, get_system_prompt())
            rag_ms = round((time.perf_counter() - t_rag) * 1000, 1)
            logger.info(f"[RAG] Context retrieval took {rag_ms}ms")
        except (FileNotFoundError, ImportError):
            # Vector store not initialized - fall back to non-RAG
            logger.warning("[RAG] Vector store not initialized, falling back to non-RAG mode")
            messages = list(parsed_history)
            messages.append({"role": "user", "content": transcript})
        except Exception as exc:
            logger.error(f"[RAG] Retrieval failed: {exc}, falling back to non-RAG mode")
            messages = list(parsed_history)
            messages.append({"role": "user", "content": transcript})
    else:
        messages = list(parsed_history)
        messages.append({"role": "user", "content": transcript})

    # Step 2: LLM
    t1 = time.perf_counter()
    try:
        ai_response = await llm.generate(messages)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI response failed: {str(exc)}")
    llm_ms = round((time.perf_counter() - t1) * 1000, 1)

    # Step 3: TTS
    t2 = time.perf_counter()
    try:
        synthesized_audio = await tts.synthesize(ai_response)
        audio_b64 = base64.b64encode(synthesized_audio).decode("utf-8")
        audio_data_url = f"data:audio/mp3;base64,{audio_b64}"
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {str(exc)}")
    tts_ms = round((time.perf_counter() - t2) * 1000, 1)

    total_ms = round((time.perf_counter() - t0) * 1000, 1)

    return VoiceProcessResponse(
        transcript=transcript,
        response=ai_response,
        audio_base64=audio_data_url,
        conversation_id=conv_id,
        latency=LatencyMetrics(
            stt_ms=stt_ms,
            rag_ms=rag_ms,
            llm_ms=llm_ms,
            tts_ms=tts_ms,
            total_ms=total_ms,
        ),
    )
