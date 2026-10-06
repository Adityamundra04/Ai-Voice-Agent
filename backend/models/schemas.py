
from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    response: str
    conversation_id: str


class SpeakRequest(BaseModel):
    text: str
    voice: str | None = None


class LatencyMetrics(BaseModel):
    stt_ms: float = 0.0
    rag_ms: float = 0.0
    llm_ms: float = 0.0
    tts_ms: float = 0.0
    total_ms: float = 0.0


class VoiceProcessResponse(BaseModel):
    transcript: str
    response: str
    audio_base64: str
    conversation_id: str
    latency: LatencyMetrics


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
