import React, { useState, useRef, useEffect } from 'react';
import MicrophoneButton from './components/MicrophoneButton';
import VoiceVisualizer from './components/VoiceVisualizer';
import Transcript from './components/Transcript';
import ChatHistory from './components/ChatHistory';
import { processVoiceAudio, checkBackendHealth } from './services/voiceApi';

export default function App() {
  const [state, setState] = useState('IDLE'); // IDLE, RECORDING, UPLOADING, TRANSCRIBING, THINKING, GENERATING_AUDIO, PLAYING, ERROR
  const [statusMessage, setStatusMessage] = useState('Ready to talk');
  const [errorMessage, setErrorMessage] = useState('');
  const [isBackendOnline, setIsBackendOnline] = useState(null);

  const [currentTranscript, setCurrentTranscript] = useState('');
  const [currentResponse, setCurrentResponse] = useState('');
  const [latency, setLatency] = useState(null);
  const [history, setHistory] = useState([]);
  const [conversationId, setConversationId] = useState(null);

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const mediaStreamRef = useRef(null);
  const currentAudioRef = useRef(null);

  // Check health on load
  useEffect(() => {
    checkBackendHealth().then((online) => {
      setIsBackendOnline(online);
      if (!online) {
        setStatusMessage('Backend server offline (run on port 8000)');
      }
    });
  }, []);

  const updateVoiceState = (newState, customMsg = null) => {
    setState(newState);
    if (customMsg) {
      setStatusMessage(customMsg);
    } else {
      switch (newState) {
        case 'IDLE':
          setStatusMessage('Ready to talk');
          break;
        case 'RECORDING':
          setStatusMessage('Listening...');
          break;
        case 'UPLOADING':
          setStatusMessage('Uploading audio...');
          break;
        case 'TRANSCRIBING':
          setStatusMessage('Transcribing with Groq Whisper...');
          break;
        case 'THINKING':
          setStatusMessage('AI is thinking...');
          break;
        case 'GENERATING_AUDIO':
          setStatusMessage('Synthesizing speech...');
          break;
        case 'PLAYING':
          setStatusMessage('AI speaking...');
          break;
        case 'ERROR':
          setStatusMessage('Error occurred');
          break;
        default:
          setStatusMessage('');
      }
    }
  };

  const handleStartRecording = async () => {
    setErrorMessage('');
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setErrorMessage('Your browser does not support microphone access.');
      updateVoiceState('ERROR', 'Microphone not supported');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;

      const mimeTypes = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/mp4',
        'audio/ogg',
      ];
      const mimeType = mimeTypes.find((t) => MediaRecorder.isTypeSupported(t)) || '';

      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      mediaRecorderRef.current = recorder;
      audioChunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = handleRecordingStopped;

      recorder.start();
      updateVoiceState('RECORDING');
    } catch (err) {
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setErrorMessage('Microphone permission was denied. Please allow microphone access in your browser settings.');
      } else if (err.name === 'NotFoundError') {
        setErrorMessage('No microphone detected. Please connect a microphone.');
      } else {
        setErrorMessage(`Microphone error: ${err.message}`);
      }
      updateVoiceState('ERROR', 'Microphone error');
    }
  };

  const handleStopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.stop();
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
      }
      updateVoiceState('UPLOADING');
    }
  };

  const handleRecordingStopped = async () => {
    const audioBlob = new Blob(audioChunksRef.current, {
      type: (audioChunksRef.current[0] && audioChunksRef.current[0].type) || 'audio/webm',
    });
    audioChunksRef.current = [];

    if (audioBlob.size === 0) {
      setErrorMessage('No audio was captured. Please try speaking again.');
      updateVoiceState('IDLE');
      return;
    }

    try {
      updateVoiceState('TRANSCRIBING');
      const result = await processVoiceAudio(audioBlob, history, conversationId);

      setCurrentTranscript(result.transcript || '(Silence)');
      setCurrentResponse(result.response);
      setLatency(result.latency);
      if (result.conversation_id) {
        setConversationId(result.conversation_id);
      }

      // Append to history
      setHistory((prev) => [
        ...prev,
        { role: 'user', content: result.transcript },
        { role: 'assistant', content: result.response },
      ]);

      // Play audio if provided
      if (result.audio_base64) {
        updateVoiceState('PLAYING');
        const audio = new Audio(result.audio_base64);
        currentAudioRef.current = audio;

        audio.onended = () => {
          updateVoiceState('IDLE');
        };
        audio.onerror = () => {
          updateVoiceState('IDLE');
        };

        await audio.play().catch(() => {
          // In case of browser autoplay policy restrictions
          updateVoiceState('IDLE');
        });
      } else {
        updateVoiceState('IDLE');
      }
    } catch (err) {
      setErrorMessage(err.message || 'Failed to process voice request.');
      updateVoiceState('ERROR', 'Processing failed');
    }
  };

  const handleStopSpeaking = () => {
    if (currentAudioRef.current) {
      currentAudioRef.current.pause();
      currentAudioRef.current = null;
    }
    updateVoiceState('IDLE');
  };

  const handleClearHistory = () => {
    setHistory([]);
    setCurrentTranscript('');
    setCurrentResponse('');
    setLatency(null);
    setConversationId(null);
    setErrorMessage('');
  };

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="brand-logo">
          <span className="logo-pulse"></span>
          <h1 className="brand-title">AI VOICE AGENT</h1>
        </div>
        <p className="brand-subtitle">Talk to me naturally</p>
        <div className="connection-pill">
          <span className={`status-dot ${isBackendOnline ? 'online' : 'offline'}`}></span>
          <span className="status-label">{isBackendOnline ? 'Backend Connected' : 'Checking Connection...'}</span>
        </div>
      </header>

      <main className="voice-stage">
        {errorMessage && (
          <div className="error-banner">
            <span className="error-icon">⚠️</span>
            <span className="error-text">{errorMessage}</span>
          </div>
        )}

        <div className="stage-card">
          <VoiceVisualizer state={state} />

          <div className="state-badge">
            <span className="state-pulse"></span>
            <span className="state-text">{statusMessage}</span>
          </div>

          <MicrophoneButton
            state={state}
            onStartRecording={handleStartRecording}
            onStopRecording={handleStopRecording}
            onStopSpeaking={handleStopSpeaking}
          />
        </div>

        <Transcript
          currentTranscript={currentTranscript}
          currentResponse={currentResponse}
          latency={latency}
          state={state}
        />

        <ChatHistory history={history} onClear={handleClearHistory} />
      </main>
    </div>
  );
}
