# Evaluation

- `harness.py`   simulated calls: an LLM plays the caller, the real VoiceSession answers, a script plays the owner on
                 WhatsApp, an LLM judge grades each call. `python -m eval.harness --runs 20` (= 200 calls).
                 `--audio` also turns caller lines into noisy 8 kHz phone audio and measures speech-recognition WER.
- `scenarios/`   one JSON per scenario (persona, owner script, expected outcome, judge criteria);
                 `_business.json` is the sample salon used by the business scenarios.
- `latency_report.py`  p50/p95 latency and cost per minute from real saved calls.
- `audio/`, `reports/` are git-ignored.

Target: task success of at least 90% over 200+ calls.
