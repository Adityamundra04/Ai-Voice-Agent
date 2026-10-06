"""
Voice activity detection (SRS CONV-3, CONV-4).

SileroVAD: small neural model (ONNX, ~2 MB), robust to noise. Downloaded on first use.
EnergyVAD: loudness-based fallback when onnxruntime or the model is unavailable.
VADSegmenter: turns a stream of 32 ms frames into speech_start / speech_end events.
"""

import logging
import math
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from backend.config import BASE_DIR, settings

logger = logging.getLogger("ai_voice_agent.vad")

FRAME_SAMPLES = 512  # 32 ms at 16 kHz (the frame size Silero expects)
FRAME_SECS = FRAME_SAMPLES / 16000
SILERO_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"


class SileroVAD:
    """Silero VAD v5 via onnxruntime: returns speech probability per 512-sample frame."""

    name = "silero"

    def __init__(self, model_path: Path):
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(model_path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        self.reset()

    def reset(self) -> None:
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros((1, 64), dtype=np.float32)

    def prob(self, frame: np.ndarray) -> float:
        x = np.concatenate([self.context, frame.reshape(1, -1).astype(np.float32)], axis=1)
        out, self.state = self.session.run(
            None, {"input": x, "state": self.state, "sr": np.array(16000, dtype=np.int64)}
        )
        self.context = x[:, -64:]
        return float(out[0][0])


class EnergyVAD:
    """Fallback: maps frame loudness (dBFS) to a 0..1 'probability'."""

    name = "energy"

    def __init__(self, floor_db: float = -50.0, ceil_db: float = -30.0):
        self.floor_db, self.ceil_db = floor_db, ceil_db

    def reset(self) -> None:
        pass

    def prob(self, frame: np.ndarray) -> float:
        rms = float(np.sqrt(np.mean(np.square(frame)) + 1e-12))
        db = 20 * math.log10(rms)
        return min(1.0, max(0.0, (db - self.floor_db) / (self.ceil_db - self.floor_db)))


def _model_path() -> Path:
    p = Path(settings.VAD_MODEL_PATH)
    return p if p.is_absolute() else BASE_DIR / p


def load_vad():
    """Silero if possible (downloads the model once), else the energy fallback."""
    path = _model_path()
    try:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            logger.info("Downloading Silero VAD model to %s", path)
            urllib.request.urlretrieve(SILERO_URL, path)
        return SileroVAD(path)
    except Exception as exc:  # missing onnxruntime, no network, bad file
        logger.warning("Silero VAD unavailable (%s); using energy VAD", exc)
        return EnergyVAD()


@dataclass
class VADEvent:
    kind: str  # "start" | "end"
    audio: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))

    @property
    def seconds(self) -> float:
        return len(self.audio) / 16000


class VADSegmenter:
    """
    Feed any amount of 16 kHz float audio; get events back.
      start: speech has lasted VAD_START_SECS (used for barge-in)
      end:   VAD_STOP_SECS of silence after speech, or the utterance hit the max length
    A short pre-roll is kept so the first syllable is not cut off.
    """

    def __init__(self, vad=None):
        self.vad = vad or load_vad()
        self.threshold = settings.VAD_THRESHOLD
        self.start_frames = max(1, math.ceil(settings.VAD_START_SECS / FRAME_SECS))
        self.stop_frames = max(1, math.ceil(settings.VAD_STOP_SECS / FRAME_SECS))
        self.max_frames = math.ceil(settings.VAD_MAX_UTTERANCE_SECS / FRAME_SECS)
        self._pending = np.zeros(0, dtype=np.float32)
        self._reset_segment()

    def _reset_segment(self) -> None:
        self.in_speech = False
        self._voiced = 0
        self._silence = 0
        self._frames: list[np.ndarray] = []
        self._preroll: deque = deque(maxlen=self.start_frames + 6)

    def push(self, audio: np.ndarray) -> list[VADEvent]:
        self._pending = np.concatenate([self._pending, audio.astype(np.float32)])
        events: list[VADEvent] = []
        while len(self._pending) >= FRAME_SAMPLES:
            frame, self._pending = self._pending[:FRAME_SAMPLES], self._pending[FRAME_SAMPLES:]
            event = self._step(frame)
            if event:
                events.append(event)
        return events

    def _step(self, frame: np.ndarray) -> VADEvent | None:
        p = self.vad.prob(frame)
        if not self.in_speech:
            self._preroll.append(frame)
            self._voiced = self._voiced + 1 if p >= self.threshold else 0
            if self._voiced >= self.start_frames:
                self.in_speech = True
                self._frames = list(self._preroll)
                self._silence = 0
                return VADEvent("start")
            return None

        self._frames.append(frame)
        # hysteresis: a slightly lower bar to stay "in speech"
        self._silence = self._silence + 1 if p < self.threshold - 0.15 else 0
        if self._silence >= self.stop_frames or len(self._frames) >= self.max_frames:
            audio = np.concatenate(self._frames)
            self._reset_segment()
            self.vad.reset()
            return VADEvent("end", audio)
        return None
