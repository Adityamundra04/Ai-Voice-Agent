import asyncio

import numpy as np

from backend.pipeline.session import VoiceSession
from backend.pipeline.vad import EnergyVAD
from tests.fakes import FakeLLM, FakeSTT, FakeTTS, chunks, silence, tone


async def feed(session, audio):
    for frame in chunks(audio):
        await session.on_audio(frame)


async def make(llm, stt=None):
    sent = []

    async def send(message):
        sent.append(message)

    session = VoiceSession(send, stt=stt or FakeSTT(), llm=llm, tts=FakeTTS(), vad=EnergyVAD(), phone_sim=False, relay=False)
    await session.start()
    await session.response_task  # greeting
    await session.on_control({"type": "playback_done"})
    return session, sent


async def test_full_turn_streams_sentences_in_order():
    session, sent = await make(FakeLLM(["Ji, ", "main bata dungi. ", "Aapka naam?"]))
    await feed(session, np.concatenate([silence(0.3), tone(1.0), silence(1.0)]))
    await session.response_task
    types = [m["type"] for m in sent]
    assert types[:3] == ["ready", "agent_text", "audio"]  # greeting
    for t in ("user_speaking", "thinking", "transcript", "metrics"):
        assert t in types
    assert types[-1] == "agent_done"
    replies = [m["text"] for m in sent if m["type"] == "agent_text"][1:]
    assert replies == ["Ji, main bata dungi.", "Aapka naam?"]
    assert session.history[-1] == {"role": "assistant", "content": "Ji, main bata dungi. Aapka naam?"}
    metrics = next(m for m in sent if m["type"] == "metrics")
    assert metrics["first_audio_ms"] >= 0 and "stt_ms" in metrics


async def test_barge_in_cancels_reply_and_keeps_only_spoken_text():
    llm = FakeLLM(["Pehla vakya hai yeh. ", "Doosra vakya hai yeh. ", "Teesra vakya hai yeh. "], delay=0.2)
    session, sent = await make(llm)
    await feed(session, np.concatenate([silence(0.3), tone(1.0), silence(1.0)]))
    await asyncio.sleep(0.3)  # first sentence sent, second not yet
    await feed(session, tone(0.5))  # caller talks over the agent
    assert any(m["type"] == "interrupt" for m in sent)
    assert session.history[-1] == {"role": "assistant", "content": "Pehla vakya hai yeh."}
    assert not session._busy()


async def test_short_noise_is_ignored():
    session, sent = await make(FakeLLM(["Hello there friend."]), stt=FakeSTT("Thank you."))
    await feed(session, np.concatenate([silence(0.3), tone(0.4), silence(1.0)]))
    await session.response_task
    assert any(m["type"] == "ignored" for m in sent)
    assert not any(m["type"] == "transcript" for m in sent)
