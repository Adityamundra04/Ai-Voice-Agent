import React, { useEffect, useRef, useState, useCallback } from 'react';
import { LiveCallClient } from '../services/liveCall';
import KnowledgeBase from './KnowledgeBase';
import { useAuth } from '../context/AuthContext';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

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

function LiveCall() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState('live'); // 'live' | 'kb'
  const [status, setStatus] = useState('idle');
  const [phoneSim, setPhoneSim] = useState(false);
  const [relayWanted, setRelayWanted] = useState(true);
  const [relayInfo, setRelayInfo] = useState(null);
  const [messages, setMessages] = useState([]);
  const [lastMetrics, setLastMetrics] = useState(null);
  const [delays, setDelays] = useState([]);
  const [error, setError] = useState('');
  const [vadName, setVadName] = useState('');
  const [kbStatus, setKbStatus] = useState({ 
    loading: true, 
    documentCount: 0, 
    indexed: false,
    error: null 
  });
  const clientRef = useRef(null);
  const agentTurnOpen = useRef(false);
  const endingRef = useRef(false);
  const statusRef = useRef('idle');
  useEffect(() => { statusRef.current = status; }, [status]);
  const logRef = useRef(null);

  // Fetch KB status on mount
  const fetchKbStatus = useCallback(async () => {
    try {
      setKbStatus(prev => ({ ...prev, loading: true, error: null }));
      // Backend uses default account (owner) for KB, no user_id query param needed
      const response = await fetch(`${API_BASE}/api/kb`);
      if (response.ok) {
        const data = await response.json();
        // Backend returns array directly, not wrapped in documents/items
        const docs = Array.isArray(data) ? data : (data.documents || data.items || []);
        setKbStatus({
          loading: false,
          documentCount: docs.length,
          indexed: docs.length > 0,
          error: null
        });
      } else {
        setKbStatus({ loading: false, documentCount: 0, indexed: false, error: 'Failed to load KB status' });
      }
    } catch (err) {
      setKbStatus({ loading: false, documentCount: 0, indexed: false, error: err.message });
    }
  }, []);

  useEffect(() => {
    fetchKbStatus();
  }, [fetchKbStatus]);

  const addAgentText = (text) => {
    setMessages((prev) => [...prev, { role: 'agent', text }]);
    agentTurnOpen.current = false;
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
        setTimeout(() => endingRef.current && end(), 10000);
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
        if (endingRef.current) { end(); break; }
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
    try { await client.start(); } catch (err) {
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
      {/* Ambient Background */}
      <div className="live-bg" />
      <div className="live-glow live-glow--peach" />
      <div className="live-glow live-glow--lavender" />
      
      {/* Floating Particles */}
      <div className="live-particles" aria-hidden="true">
        {[...Array(20)].map((_, i) => (
          <div key={i} className="live-particle" style={{ 
            left: `${Math.random() * 100}%`, 
            top: `${Math.random() * 100}%`,
            animationDelay: `${Math.random() * 8}s`,
            animationDuration: `${6 + Math.random() * 4}s`,
          }} />
        ))}
      </div>

      {/* Floating Feature Labels */}
      <div className="live-floating-labels" aria-hidden="true">
        <div className="live-float-label" style={{ top: '14%', left: '8%', animationDelay: '0s' }}>
          <span className="live-float-icon">🤖</span>
          <span className="live-float-text">AI Agent</span>
        </div>
        <div className="live-float-label" style={{ top: '20%', right: '10%', animationDelay: '2s' }}>
          <span className="live-float-icon">🎙</span>
          <span className="live-float-text">Speak Freely</span>
        </div>
        <div className="live-float-label" style={{ bottom: '20%', left: '10%', animationDelay: '4s' }}>
          <span className="live-float-icon">📞</span>
          <span className="live-float-text">Live Call</span>
        </div>
        <div className="live-float-label" style={{ bottom: '14%', right: '8%', animationDelay: '6s' }}>
          <span className="live-float-icon">💚</span>
          <span className="live-float-text">WhatsApp</span>
        </div>
      </div>

      <header className="live-header">
        <div className="live-mode-selector">
          <button
            className={`live-mode-tab ${activeTab === 'live' ? 'active' : ''}`}
            onClick={() => setActiveTab('live')}
            aria-selected={activeTab === 'live'}
          >
            <span className="live-mode-icon">📞</span>
            <span className="live-mode-label">Live call</span>
          </button>
          <button
            className={`live-mode-tab ${activeTab === 'kb' ? 'active' : ''}`}
            onClick={() => { setActiveTab('kb'); fetchKbStatus(); }}
            aria-selected={activeTab === 'kb'}
          >
            <span className="live-mode-icon">🎙</span>
            <span className="live-mode-label">Push-to-talk</span>
          </button>
        </div>
        <h1 className="live-title">
          <span className="live-status-dot" />
          LIVE CALL
        </h1>
        <p className="live-subtitle">Talk naturally in Hindi or English. Interrupt any time.</p>
      </header>

      {error && (
        <div className="live-error-banner">
          <span className="live-error-icon">⚠️</span>
          <span className="live-error-text">{error}</span>
        </div>
      )}

      {activeTab === 'live' ? (
        <main className="live-main">
          <div className="live-assistant-panel">
            {/* AI Orb */}
            <div className="live-orb-wrapper">
              <div className={`live-orb live-orb--${status}`} />
              <div className="live-orb-ring live-orb-ring-1" />
              <div className="live-orb-ring live-orb-ring-2" />
              <div className="live-orb-ring live-orb-ring-3" />
              <div className="live-orb-ring live-orb-ring-4" />
              <div className="live-orb-core" />
            </div>

            {/* Status */}
            <div className="live-status-pill">
              <span className="live-status-text">{LABELS[status]}</span>
            </div>

            {/* Primary Button */}
            <div className="live-primary-actions">
              {!inCall ? (
                <button 
                  className="live-btn live-btn--start" 
                  onClick={start} 
                  disabled={status === 'connecting'}
                >
                  Start call
                </button>
              ) : (
                <>
                  {status === 'agent' && (
                    <button className="live-btn live-btn--interrupt" onClick={() => clientRef.current.interrupt()}>
                      Stop agent
                    </button>
                  )}
                  <button className="live-btn live-btn--end" onClick={end}>
                    End call
                  </button>
                </>
              )}
            </div>

            {/* Settings */}
            <div className="live-settings">
              <label className="live-toggle">
                <input
                  type="checkbox"
                  checked={phoneSim}
                  disabled={inCall}
                  onChange={(e) => setPhoneSim(e.target.checked)}
                />
                <span className="live-toggle-track"></span>
                <span className="live-toggle-thumb"></span>
                <span className="live-toggle-label">Phone-quality audio (8 kHz simulation)</span>
              </label>
              <label className="live-toggle">
                <input
                  type="checkbox"
                  checked={relayWanted}
                  disabled={inCall}
                  onChange={(e) => setRelayWanted(e.target.checked)}
                />
                <span className="live-toggle-track"></span>
                <span className="live-toggle-thumb"></span>
                <span className="live-toggle-label">Relay the caller to my WhatsApp</span>
              </label>
            </div>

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
            <div className="live-kb-status">
              <span className="live-kb-dot" style={{ backgroundColor: kbStatus.loading ? '#f59e0b' : kbStatus.indexed ? '#22c55e' : '#ef4444' }} />
              <span>
                {kbStatus.loading 
                  ? 'Knowledge Base: Loading...' 
                  : kbStatus.indexed 
                    ? `Knowledge Base: Ready (${kbStatus.documentCount} document${kbStatus.documentCount !== 1 ? 's' : ''} indexed)`
                    : kbStatus.error
                      ? `Knowledge Base: ${kbStatus.error}`
                      : 'Knowledge Base: No documents uploaded'}
              </span>
            </div>
          </div>

          {/* Conversation + Metrics */}
          <div className="live-lower-section">
            <div className="live-conversation-panel">
              <div className="live-conversation-header">
                <h3 className="live-conversation-title">Conversation</h3>
                <button className="live-btn-live live-btn-clear" onClick={() => {
                  setMessages([]);
                  setCurrentTransient('');
                }}>
                  Clear
                </button>
              </div>
              <div className="live-log" ref={logRef}>
                {messages.length === 0 && (
                  <div className="live-empty-conversation">
                    <span className="live-empty-icon">💬</span>
                    <p className="live-empty-text">The conversation will appear here.</p>
                  </div>
                )}
                {messages.map((m, i) => (
                  <div key={i} className={`live-bubble live-bubble--${m.role}`}>
                    <span className="live-bubble__who">
                      {m.role === 'user' ? 'Caller (you)' : m.role === 'owner' ? 'Owner on WhatsApp' : 'Agent'}
                    </span>
                    <span className="live-bubble__text">{m.text}</span>
                    {m.relayed && <span className="live-bubble__tag live-bubble__tag--ok">sent to WhatsApp</span>}
                    {m.interrupted && <span className="live-bubble__tag">interrupted</span>}
                  </div>
                ))}
              </div>
            </div>

            <div className="live-metrics-panel">
              <h3 className="live-metrics-title">Performance</h3>
              <div className="live-metrics-grid">
                <div className="live-metric-card">
                  <span className="live-metric-label">Reply delay (last)</span>
                  <span className="live-metric-value">{lastMetrics ? `${Math.round(lastMetrics.first_audio_ms)} ms` : '-'}</span>
                </div>
                <div className="live-metric-card">
                  <span className="live-metric-label">Average ({delays.length} turns)</span>
                  <span className="live-metric-value">{avg(delays) !== null ? `${avg(delays)} ms` : '-'}</span>
                </div>
                <div className="live-metric-card live-metric-card--breakdown">
                  <span className="live-metric-label">Last turn breakdown</span>
                  <span className="live-metric-detail">
                    {lastMetrics
                      ? `STT ${Math.round(lastMetrics.stt_ms)} · LLM ${Math.round(lastMetrics.llm_ttft_ms || 0)} · TTS ${Math.round(lastMetrics.tts_first_ms)} ms`
                      : 'Speak to see where the time goes'}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </main>
      ) : (
        <KnowledgeBase />
      )}
    </div>
  );
}

export default LiveCall;
