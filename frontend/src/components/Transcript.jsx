import React from 'react';

export default function Transcript({ currentTranscript, currentResponse, latency, state }) {
  if (!currentTranscript && !currentResponse && state === 'IDLE') {
    return null;
  }

  return (
    <div className="current-turn-card glass-card">
      {currentTranscript && (
        <div className="turn-message user-turn glass-card">
          <div className="turn-badge gradient-text">You</div>
          <p className="turn-text">{currentTranscript}</p>
        </div>
      )}

      {state === 'THINKING' && (
        <div className="turn-message ai-turn thinking glass-card">
          <div className="turn-badge ai-badge gradient-text">AI</div>
          <p className="turn-text thinking-dots">Thinking<span>.</span><span>.</span><span>.</span></p>
        </div>
      )}

      {currentResponse && (
        <div className="turn-message ai-turn glass-card">
          <div className="turn-badge ai-badge gradient-text">AI</div>
          <p className="turn-text">{currentResponse}</p>
        </div>
      )}

      {latency && latency.total_ms > 0 && (
        <div className="latency-bar glass-card">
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