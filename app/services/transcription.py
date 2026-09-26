import os
import tempfile
from typing import Any, Dict
from faster_whisper import WhisperModel

_model: WhisperModel | None = None


def get_whisper_model() -> WhisperModel:
    """
    Returns a cached instance of WhisperModel.
    Loads whisper-small on CPU using int8 quantization for speed and low memory footprint.
    """
    global _model
    if _model is None:
        _model = WhisperModel("small", device="cpu", compute_type="int8")
    return _model


def transcribe_audio(audio_bytes: bytes) -> Dict[str, Any]:
    """
    Transcribes raw audio bytes using the local Whisper-small model.
    Supports English, Hindi, Hinglish, and automatic language detection.
    """
    model = get_whisper_model()

    # On Windows, NamedTemporaryFile must be closed before reading by another handle
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".webm")
    try:
        with os.fdopen(tmp_fd, "wb") as tmp_file:
            tmp_file.write(audio_bytes)

        # Transcribe audio; faster-whisper decodes WebM/Opus natively via PyAV
        segments, info = model.transcribe(
            tmp_path,
            beam_size=5,
            vad_filter=True,  # Voice activity detection to ignore silence
        )

        transcript_text = " ".join(segment.text.strip() for segment in segments).strip()

        return {
            "text": transcript_text,
            "language": info.language,
            "language_probability": round(float(info.language_probability), 3),
        }
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
