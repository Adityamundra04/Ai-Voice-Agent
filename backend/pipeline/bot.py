"""
Streaming call pipeline (Week 1-2). SRS: CALL-2, CONV-3..5.

Plan: Pipecat pipeline
    transport (browser WS / telephony WS)
      -> Silero VAD + turn detection
      -> STT (Groq Whisper per utterance)
      -> LLM (Groq, streamed tokens, tool calling)
      -> sentence splitter -> TTS (Edge in dev, Google WaveNet in prod)
      -> transport out (interruptible: barge-in)
Fixed phrases come from prompts.py and are played from cached audio.
"""
