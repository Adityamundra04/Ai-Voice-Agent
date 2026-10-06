import React, { useEffect, useRef, useState } from 'react';
import { LiveCallClient } from '../services/liveCall';

const LABELS = {
  idle: 'Press Start to begin a call',
  connecting: 'Connecting...',
  listening: 'Listening',
  user: 'You are speaking',
  thinking: 'Thinking...',
  agent: 'Agent speaking (just talk to interrupt)',
  waiting_owner: 'Waiting for your reply on WhatsApp...',
  ended: 'Call ended',
};

const avg = (values) =>
  values.length ? Math.round(values.reduce((a, b) => a + b, 0) / values.length) : null;

export default function LiveCall() {
  const [status, setStatus] = useState('idle');
  const [phoneSim, setPhoneSim] = useState(false);
  const [relayWanted, setRelayWanted] = useState(true);
  const [relayInfo, setRelayInfo] = useState(null);
  const [messages, setMessages] = useState([]);
  const [lastMetrics, setLastMetrics] = useState(null);
  const [delays, setDelays] = useState([]);
  const [error, setError] = useState('');
  const [vadName, setVadName] = useState('');
  const clientRef = useRef(null);
  const agentTurnOpen = useRef(false);
  const endingRef = useRef(false);
  const statusRef = useRef('idle');
  useEffect(() => {
    statusRef.current = status;
  }, [status]);
  const logRef = useRef(null);

  useEffect(() => () => clientRef.current && clientRef.current.stop(), []);
  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [messages]);

  const addAgentText = (text) => {
    setMessages((prev) => {
      const last = prev[prev.length - 1];
      if (agentTurnOpen.current && last && last.role === 'agent') {
        return [...prev.slice(0, -1), { ...last, text: `${last.text} ${text}` }];
      }
      agentTurnOpen.current = true;
      return [...prev, { role: 'agent', text }];
    });
  };

  const onEvent = (msg) => {
    switch (msg.type) {
      case 'ready':
        setVadName(msg.vad);
        setRelayInfo({ on: msg.relay, callId: msg.call_id });
        setStatus('listening');
        break;
      case 'relay_sent':
        setMessages((prev) => {
          const i = prev.map((m) => m.role).lastIndexOf('user');
          return i < 0 ? prev : prev.map((m, j) => (j === i ? { ...m, relayed: true } : m));
        });
        break;
      case 'waiting_owner':
        setStatus((s) => (s === 'agent' || s === 'thinking' ? 'waiting_owner' : s));
        break;
      case 'owner_message':
        agentTurnOpen.current = false;
        setMessages((prev) => [...prev, { role: 'owner', text: msg.text }]);
        break;
      case 'call_ended':
        endingRef.current = true;
        setTimeout(() => endingRef.current && end(), 10000); // safety net if playback never reports done
        break;
      case 'user_speaking':
        setStatus('user');
        break;
      case 'thinking':
        setStatus('thinking');
        break;
      case 'transcript':
        agentTurnOpen.current = false;
        setMessages((prev) => [...prev, { role: 'user', text: msg.text }]);
        break;
      case 'agent_text':
        addAgentText(msg.text);
        setStatus('agent');
        break;
      case 'interrupt':
        agentTurnOpen.current = false;
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          return last && last.role === 'agent' ? [...prev.slice(0, -1), { ...last, interrupted: true }] : prev;
        });
        break;
      case 'agent_done':
        agentTurnOpen.current = false;
        break;
      case 'playback_done':
        if (endingRef.current) {
          end();
          break;
        }
        setStatus((s) => (s === 'agent' ? 'listening' : s));
        break;
      case 'metrics':
        setLastMetrics(msg);
        setDelays((prev) => [...prev, msg.first_audio_ms].slice(-20));
        break;
      case 'error':
        setError(msg.message);
        break;
      case 'closed':
        setStatus('ended');
        break;
      default:
        break;
    }
  };

  const start = async () => {
    setError('');
    setMessages([]);
    setDelays([]);
    setLastMetrics(null);
    endingRef.current = false;
    setRelayInfo(null);
    setStatus('connecting');
    const client = new LiveCallClient({ phoneSim, relay: relayWanted, onEvent });
    clientRef.current = client;
    try {
      await client.start();
    } catch (err) {
      setError(err.name === 'NotAllowedError' ? 'Microphone permission was denied.' : err.message);
      client.stop();
      clientRef.current = null;
      setStatus('idle');
    }
  };

  const end = () => {
    endingRef.current = false;
    if (clientRef.current) clientRef.current.stop();
    clientRef.current = null;
    setStatus('ended');
  };

  const inCall = !['idle', 'ended', 'connecting'].includes(status);

  return (
    <div className="live-call">
      <header className="app-header">
        <div className="brand-logo">
          <span className="logo-pulse"></span>
          <h1 className="brand-title">LIVE CALL</h1>
        </div>
        <p className="brand-subtitle">Talk naturally in Hindi or English. Interrupt any time.</p>
      </header>

      {error && (
        <div className="error-banner">
          <span className="error-icon">⚠️</span>
          <span className="error-text">{error}</span>
        </div>
      )}

      <div className="stage-card">
        <div className={`live-orb live-orb--${status}`} />
        <div className="state-badge">
          <span className="state-pulse"></span>
          <span className="state-text">{LABELS[status]}</span>
        </div>

        <div className="live-actions">
          {!inCall ? (
            <button className="live-btn live-btn--start" onClick={start} disabled={status === 'connecting'}>
              Start call
            </button>
          ) : (
            <>
              {status === 'agent' && (
                <button className="live-btn" onClick={() => clientRef.current.interrupt()}>
                  Stop agent
                </button>
              )}
              <button className="live-btn live-btn--end" onClick={end}>
                End call
              </button>
            </>
          )}
        </div>

        <label className="live-toggle">
          <input
            type="checkbox"
            checked={phoneSim}
            disabled={inCall}
            onChange={(e) => setPhoneSim(e.target.checked)}
          />
          Phone-quality audio (8 kHz simulation)
        </label>
        <label className="live-toggle">
          <input
            type="checkbox"
            checked={relayWanted}
            disabled={inCall}
            onChange={(e) => setRelayWanted(e.target.checked)}
          />
          Relay the caller to my WhatsApp
        </label>
        {relayInfo && (
          <p className="live-hint">
            {relayInfo.on
              ? `Relay on: call #${relayInfo.callId}. Reply on WhatsApp; /msg takes a message, /end ends the call.`
              : relayWanted
                ? 'Relay off: no channel configured on the server (check RELAY_CHANNEL and Twilio settings).'
                : 'Relay off: the agent answers by itself.'}
          </p>
        )}
        {vadName && <p className="live-hint">Turn detection: {vadName === 'silero' ? 'Silero VAD' : 'energy (fallback)'}</p>}
      </div>

      <div className="live-metrics">
        <div className="live-metric">
          <span className="live-metric__label">Reply delay (last)</span>
          <span className="live-metric__value">{lastMetrics ? `${Math.round(lastMetrics.first_audio_ms)} ms` : '-'}</span>
        </div>
        <div className="live-metric">
          <span className="live-metric__label">Average ({delays.length} turns)</span>
          <span className="live-metric__value">{avg(delays) !== null ? `${avg(delays)} ms` : '-'}</span>
        </div>
        <div className="live-metric live-metric--wide">
          <span className="live-metric__label">Last turn breakdown</span>
          <span className="live-metric__detail">
            {lastMetrics
              ? `STT ${Math.round(lastMetrics.stt_ms)} · LLM first token ${Math.round(lastMetrics.llm_ttft_ms || 0)} · TTS ${Math.round(lastMetrics.tts_first_ms)} ms`
              : 'Speak to see where the time goes'}
          </span>
        </div>
      </div>

      <div className="live-log" ref={logRef}>
        {messages.length === 0 && <p className="live-hint">The conversation will appear here.</p>}
        {messages.map((m, i) => (
          <div key={i} className={`live-bubble live-bubble--${m.role}`}>
            <span className="live-bubble__who">
              {m.role === 'user' ? 'Caller (you)' : m.role === 'owner' ? 'Owner on WhatsApp' : 'Agent'}
            </span>
            <span>{m.text}</span>
            {m.relayed && <span className="live-bubble__tag live-bubble__tag--ok">sent to WhatsApp</span>}
            {m.interrupted && <span className="live-bubble__tag">interrupted</span>}
          </div>
        ))}
      </div>
    </div>
  );
}
