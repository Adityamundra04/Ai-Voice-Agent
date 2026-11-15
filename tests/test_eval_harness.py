"""The evaluation harness runs real sessions with simulated callers (fake LLMs here: no network)."""

from types import SimpleNamespace

import pytest

from backend.db import recorder as recorder_mod
from eval import harness
from tests.platform import ScriptedLLM


class Judge(ScriptedLLM):
    async def generate(self, messages):
        self.seen.append(messages)
        return '{"pass": true, "reason": "ok"}'


@pytest.fixture
def fresh_recorder(monkeypatch):
    rec = recorder_mod.CallRecorder()
    monkeypatch.setattr(recorder_mod, "recorder", rec)
    import backend.business.kb as kb_mod
    import backend.business.slots as slots_mod

    monkeypatch.setattr(kb_mod, "recorder", rec)
    import backend.pipeline.session as session_mod

    monkeypatch.setattr(slots_mod, "recorder", rec)
    monkeypatch.setattr(session_mod, "default_recorder", rec)
    return rec


def args(**kw):
    base = dict(runs=1, only="", audio=False, concurrency=2, relay_timeout=1.0, max_turns=3,
                caller_model="", judge_model="", no_save=True)
    return SimpleNamespace(**{**base, **kw})


async def test_relay_scenario_with_owner_bot(fresh_recorder):
    providers = harness.Providers(
        agent_llm=ScriptedLLM(["OK", "रोहन जी, आदित्य जी कह रहे हैं कि वे 8 बजे पहुँच जाएँगे।"]),
        caller_llm=ScriptedLLM(["Aditya aa raha hai dinner pe? 8 baje?", "[HANGUP]"]),
        judge_llm=Judge([]))
    results, text = await harness.run_all(args(only="friend_hindi"), providers)
    r = results[0]
    assert r.passed, (r.checks, r.error, r.transcript)
    assert r.outcome == "relayed" and any(who == "owner" for who, _ in r.transcript)
    assert any("caller says" in m for m in r.owner_messages)
    assert "Task success: **1/1 = 100%**" in text


async def test_timeout_and_business_booking(fresh_recorder):
    from datetime import timedelta

    from backend.tools import scheduling as sch

    tomorrow = (sch.now() + timedelta(days=1)).date().isoformat()
    agent = ScriptedLLM([
        f'ACTION {{"tool": "book", "day": "{tomorrow}", "time": "4pm", "service": "Haircut", "name": "Ravi"}}',
        "Your haircut is booked for tomorrow at 4 PM.",
    ])
    providers = harness.Providers(agent_llm=agent, caller_llm=ScriptedLLM(["Book a haircut tomorrow 4pm, I'm Ravi. Yes confirm.", "[HANGUP]"]),
                                  judge_llm=Judge([]))
    results, text = await harness.run_all(args(only="business_booking"), providers)
    r = results[0]
    assert r.checks.get("appointment") and r.outcome == "booked", (r.checks, r.error, r.transcript)


def test_wer():
    assert harness.wer("kal shaam paanch baje", "kal sham paanch baje") == 0.25
    assert harness.wer("", "x") == 0.0
