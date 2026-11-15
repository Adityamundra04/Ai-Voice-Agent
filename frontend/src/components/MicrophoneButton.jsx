import React from 'react';

export default function MicrophoneButton({ state, onStartRecording, onStopRecording, onStopSpeaking }) {
  const isRecording = state === 'RECORDING';
  const isProcessing = ['UPLOADING', 'TRANSCRIBING', 'THINKING', 'GENERATING_AUDIO'].includes(state);
  const isPlaying = state === 'PLAYING';

  if (isPlaying) {
    return (
      <div className="mic-control-wrap">
        <button
          type="button"
          className="btn-mic btn-speaking btn-3d"
          onClick={onStopSpeaking}
          title="Click to interrupt AI"
        >
          <span className="mic-icon">⏹</span>
          <span className="mic-label">Stop Speaking</span>
        </button>
      </div>
    );
  }

  return (
    <div className="mic-control-wrap">
      <button
        type="button"
        className={`btn-mic ${isRecording ? 'btn-recording' : ''} ${isProcessing ? 'btn-processing' : ''} btn-3d`}
        onClick={isRecording ? onStopRecording : onStartRecording}
        disabled={isProcessing}
      >
        <span className="mic-icon">
          {isRecording ? '🔴' : isProcessing ? '⏳' : '🎤'}
        </span>
        <span className="mic-label">
          {isRecording
            ? 'Recording... Click to Stop'
            : isProcessing
            ? 'Processing...'
            : 'Start Talking'}
        </span>
      </button>
    </div>
  );
}