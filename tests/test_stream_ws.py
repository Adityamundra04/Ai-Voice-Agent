import json

import numpy as np
from fastapi.testclient import TestClient

import backend.pipeline.session as session_mod
import backend.pipeline.vad as vad_mod
from backend.main import app
from tests.fakes import FakeLLM, FakeSTT, FakeTTS, chunks, silence, tone


def test_browser_websocket_round_trip(monkeypatch):
    monkeypatch.setattr(session_mod, "get_stt_provider", lambda: FakeSTT("Hello, is Aditya free today?"))
    monkeypatch.setattr(session_mod, "get_llm_provider", lambda: FakeLLM(["I will check with him right away. "]))
    monkeypatch.setattr(session_mod, "get_tts_provider", lambda: FakeTTS())
    monkeypatch.setattr(vad_mod, "load_vad", lambda: vad_mod.EnergyVAD())

    with TestClient(app) as client, client.websocket_connect("/ws/browser") as ws:
        assert ws.receive_json()["type"] == "ready"
        assert ws.receive_json()["type"] == "agent_text"  # greeting
        assert ws.receive_json()["type"] == "audio"
        ws.send_text(json.dumps({"type": "playback_done"}))
        for frame in chunks(np.concatenate([silence(0.3), tone(1.0), silence(1.0)])):
            ws.send_bytes(frame)
        seen = []
        while not seen or seen[-1]["type"] != "agent_done":
            seen.append(ws.receive_json())
            assert len(seen) < 20
        texts = [m.get("text") for m in seen if m["type"] in ("transcript", "agent_text")]
        assert texts == ["Hello, is Aditya free today?", "I will check with him right away."]
