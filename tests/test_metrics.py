from backend.metrics.cost import CallUsage, call_cost_inr
from backend.metrics.timing import StageTimer, percentiles


def test_one_minute_call_is_under_one_rupee():
    usage = CallUsage(call_seconds=60, stt_seconds=30, llm_input_tokens=9000,
                      llm_output_tokens=400, tts_chars=300, messages=6)
    cost = call_cost_inr(usage, usd_to_inr=88)
    assert cost["inr_per_min"] < 1.0
    assert cost["over_budget"] is False


def test_percentiles_and_timer():
    assert percentiles([])["count"] == 0
    p = percentiles(range(1, 101))
    assert p["p50"] == 50.5 and p["p95"] > 90
    t = StageTimer()
    with t.measure("stt"):
        pass
    assert t.summary()["stt"]["count"] == 1
