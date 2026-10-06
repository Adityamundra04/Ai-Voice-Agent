import numpy as np

from backend.pipeline.vad import EnergyVAD, VADSegmenter
from tests.fakes import silence, tone


def test_segmenter_finds_one_utterance():
    seg = VADSegmenter(EnergyVAD())
    events = seg.push(np.concatenate([silence(0.5), tone(1.0), silence(1.0)]))
    kinds = [e.kind for e in events]
    assert kinds == ["start", "end"]
    # utterance = speech + pre-roll + trailing silence, roughly 1.6-2.0 s
    assert 1.4 < events[1].seconds < 2.2


def test_short_click_is_not_speech():
    seg = VADSegmenter(EnergyVAD())
    assert seg.push(np.concatenate([silence(0.3), tone(0.06), silence(1.0)])) == []
