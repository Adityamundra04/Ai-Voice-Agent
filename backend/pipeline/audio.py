"""Small audio helpers: PCM16 <-> float, resampling, WAV encoding, phone-line simulation."""

import io
import wave

import numpy as np

SAMPLE_RATE = 16000  # pipeline rate (browser and VAD); phone audio is converted to this


def pcm16_to_float(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


def float_to_pcm16(x: np.ndarray) -> bytes:
    return (np.clip(x, -1.0, 1.0) * 32767).astype("<i2").tobytes()


def resample(x: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Linear-interpolation resampling (good enough for speech at these rates)."""
    if src_rate == dst_rate or len(x) == 0:
        return x
    n_out = max(1, int(round(len(x) * dst_rate / src_rate)))
    positions = np.linspace(0, len(x) - 1, n_out)
    return np.interp(positions, np.arange(len(x)), x).astype(np.float32)


def pcm16_to_wav(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Wrap raw mono PCM16 in a WAV container (what Whisper expects as a file)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return buf.getvalue()


_rng = np.random.default_rng(7)


def simulate_phone_line(x: np.ndarray, noise_db: float = -45.0) -> np.ndarray:
    """Make browser audio sound like a phone call: 8 kHz bandwidth plus light noise."""
    narrow = resample(resample(x, SAMPLE_RATE, 8000), 8000, SAMPLE_RATE)[: len(x)]
    if len(narrow) < len(x):
        narrow = np.pad(narrow, (0, len(x) - len(narrow)))
    noise = _rng.normal(0, 10 ** (noise_db / 20), size=len(x)).astype(np.float32)
    return np.clip(narrow + noise, -1.0, 1.0).astype(np.float32)
