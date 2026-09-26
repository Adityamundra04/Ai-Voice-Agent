import React from 'react';

export default function Transcript({ currentTranscript, currentResponse, latency, state }) {
  if (!currentTranscript && !currentResponse && state === 'IDLE') {
    return null;
  }

  return (
    <div className="current-turn-card">
      {currentTranscript && (
        <div className="turn-message user-turn">
          <div className="turn-badge">You</div>
          <p className="turn-text">{currentTranscript}</p>
        </div>
      )}

      {state === 'THINKING' && (
        <div className="turn-message ai-turn thinking">
          <div className="turn-badge ai-badge">AI</div>
          <p className="turn-text thinking-dots">Thinking<span>.</span><span>.</span><span>.</span></p>
        </div>
      )}

      {currentResponse && (
        <div className="turn-message ai-turn">
          <div className="turn-badge ai-badge">AI</div>
          <p className="turn-text">{currentResponse}</p>
        </div>
      )}

      {latency && latency.total_ms > 0 && (
        <div className="latency-bar">
          <span className="latency-item">STT: <strong>{latency.stt_ms}ms</strong></span>
          <span className="latency-divider">•</span>
          <span className="latency-item">LLM: <strong>{latency.llm_ms}ms</strong></span>
          <span className="latency-divider">•</span>
          <span className="latency-item">TTS: <strong>{latency.tts_ms}ms</strong></span>
          <span className="latency-divider">•</span>
          <span className="latency-item total">Total: <strong>{(latency.total_ms / 1000).toFixed(2)}s</strong></span>
        </div>
      )}
    </div>
  );
}
