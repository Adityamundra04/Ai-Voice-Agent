import React from 'react';

export default function VoiceVisualizer({ state }) {
  const isActive = state === 'RECORDING' || state === 'PLAYING';
  const mode = state === 'RECORDING' ? 'wave-recording' : state === 'PLAYING' ? 'wave-playing' : 'wave-idle';

  return (
    <div className={`voice-visualizer ${mode}`}>
      <div className="wave-bar bar-1"></div>
      <div className="wave-bar bar-2"></div>
      <div className="wave-bar bar-3"></div>
      <div className="wave-bar bar-4"></div>
      <div className="wave-bar bar-5"></div>
      <div className="wave-bar bar-6"></div>
      <div className="wave-bar bar-7"></div>
      <div className="wave-bar bar-8"></div>
    </div>
  );
}
