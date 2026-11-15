// Empty string = same origin (Vite dev proxy handles it in dev).
// Set VITE_BACKEND_URL to point at an absolute backend in production.
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || '';

export async function checkBackendHealth() {
  try {
    const res = await fetch(`${BACKEND_URL}/health`, { method: 'GET' });
    if (!res.ok) return false;
    const data = await res.json();
    return data.status === 'healthy';
  } catch {
    return false;
  }
}

export async function processVoiceAudio(audioBlob, history = [], conversationId = null) {
  const formData = new FormData();
  formData.append('file', audioBlob, 'recording.webm');

  if (history && history.length > 0) {
    formData.append('history', JSON.stringify(history));
  }
  if (conversationId) {
    formData.append('conversation_id', conversationId);
  }

  const response = await fetch(`${BACKEND_URL}/api/voice/process`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    let errorMsg = `Server error (${response.status})`;
    try {
      const errJson = await response.json();
      if (errJson.error && errJson.error.message) {
        errorMsg = errJson.error.message;
      } else if (errJson.detail) {
        errorMsg = errJson.detail;
      }
    } catch {
      // fallback
    }
    throw new Error(errorMsg);
  }

  return await response.json();
}
