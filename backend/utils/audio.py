import os
import tempfile
from collections.abc import Generator
from contextlib import contextmanager

from fastapi import HTTPException

from backend.config import settings

SUPPORTED_AUDIO_TYPES = {
    "audio/webm",
    "audio/wav",
    "audio/wave",
    "audio/x-wav",
    "audio/mp3",
    "audio/mpeg",
    "audio/ogg",
    "audio/mp4",
    "audio/x-m4a",
    "video/webm",  # Some browsers send audio inside webm container with video/webm mime
}


def validate_audio(audio_bytes: bytes, content_type: str | None = None) -> None:
    """Validates the size and content type of the received audio."""
    if not audio_bytes or len(audio_bytes) == 0:
        raise HTTPException(status_code=400, detail="Audio file is missing or empty.")

    if len(audio_bytes) > settings.MAX_AUDIO_SIZE_BYTES:
        max_mb = settings.MAX_AUDIO_SIZE_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=400,
            detail=f"Audio file exceeds the maximum allowed size of {max_mb}MB.",
        )

    if content_type:
        base_type = content_type.split(";")[0].strip().lower()
        if base_type not in SUPPORTED_AUDIO_TYPES and not base_type.startswith("audio/"):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported audio type '{content_type}'. Please use WebM, WAV, or MP3.",
            )


@contextmanager
def save_temp_audio(audio_bytes: bytes, suffix: str = ".webm") -> Generator[str, None, None]:
    """
    Safely writes audio bytes to a temporary file, yields the file path,
    and guarantees file cleanup after context exit.
    """
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(tmp_fd, "wb") as f:
            f.write(audio_bytes)
        yield tmp_path
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
