import React, { useState } from 'react';
import App from './App';
import LiveCall from './components/LiveCall';

export default function Root() {
  const [mode, setMode] = useState('live');
  return (
    <div className="app-container">
      <nav className="mode-tabs">
        <button className={`mode-tab ${mode === 'live' ? 'active' : ''}`} onClick={() => setMode('live')}>
          Live call
        </button>
        <button className={`mode-tab ${mode === 'ptt' ? 'active' : ''}`} onClick={() => setMode('ptt')}>
          Push-to-talk (old)
        </button>
      </nav>
      {mode === 'live' ? <LiveCall /> : <App />}
    </div>
  );
}
