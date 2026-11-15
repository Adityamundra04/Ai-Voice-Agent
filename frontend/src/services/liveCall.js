// Live call client: streams the microphone to /ws/browser and plays the
// agent's audio replies in order. Stops playback instantly on interrupt.
// Empty string = same origin (Vite dev proxy handles it in dev).
// Set VITE_BACKEND_URL to point at an absolute backend in production.
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || '';

// Resolve the websocket base from the current page when no explicit URL is set.
function wsBase() {
  if (BACKEND_URL) return BACKEND_URL.replace(/^http/, 'ws');
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${window.location.host}`;
}

export class LiveCallClient {
  constructor({ phoneSim = false, relay = true, onEvent = () => {} } = {}) {
    this.phoneSim = phoneSim;
    this.relay = relay;
    this.onEvent = onEvent;
    this.sources = new Set();
    this.pending = 0;
    this.generation = 0;
    this.nextTime = 0;
    this.decodeChain = Promise.resolve();
  }

  async start() {
    const query = new URLSearchParams({ phone: String(this.phoneSim), relay: String(this.relay) });
    const url = `${wsBase()}/ws/browser?${query}`;
    this.ws = new WebSocket(url);
    this.ws.binaryType = 'arraybuffer';
    await new Promise((resolve, reject) => {
      this.ws.onopen = resolve;
      this.ws.onerror = () => reject(new Error(`Cannot connect to ${url}. Is the backend running?`));
    });
    this.ws.onmessage = (e) => this._onMessage(JSON.parse(e.data));
    this.ws.onclose = () => this.onEvent({ type: 'closed' });

    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    this.micCtx = new AudioContext();
    await this.micCtx.audioWorklet.addModule('/pcm-capture-worklet.js');
    const source = this.micCtx.createMediaStreamSource(this.stream);
    this.worklet = new AudioWorkletNode(this.micCtx, 'pcm-capture');
    this.worklet.port.onmessage = (e) => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(e.data);
    };
    const mute = this.micCtx.createGain();
    mute.gain.value = 0; // keep the node running without echoing the mic
    source.connect(this.worklet).connect(mute).connect(this.micCtx.destination);

    this.playCtx = new AudioContext();
  }

  interrupt() {
    this._stopPlayback();
    this._send({ type: 'interrupt' });
  }

  stop() {
    this._stopPlayback();
    if (this.ws) this.ws.close();
    if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
    if (this.micCtx) this.micCtx.close();
    if (this.playCtx) this.playCtx.close();
  }

  _send(message) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(message));
  }

  _onMessage(msg) {
    if (msg.type === 'audio') this._enqueue(msg.data);
    else if (msg.type === 'interrupt') this._stopPlayback();
    this.onEvent(msg);
  }

  _enqueue(b64) {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const generation = this.generation;
    this.pending += 1;
    // decode one after another so sentences always play in order
    this.decodeChain = this.decodeChain
      .then(() => this.playCtx.decodeAudioData(bytes.buffer))
      .then((buffer) => {
        if (generation !== this.generation) return; // interrupted meanwhile
        const node = this.playCtx.createBufferSource();
        node.buffer = buffer;
        node.connect(this.playCtx.destination);
        const at = Math.max(this.playCtx.currentTime + 0.02, this.nextTime);
        node.start(at);
        this.nextTime = at + buffer.duration;
        this.sources.add(node);
        node.onended = () => {
          this.sources.delete(node);
          this._checkDone();
        };
      })
      .catch(() => {})
      .finally(() => {
        this.pending -= 1;
        this._checkDone();
      });
  }

  _checkDone() {
    if (this.pending === 0 && this.sources.size === 0) {
      this._send({ type: 'playback_done' });
      this.onEvent({ type: 'playback_done' });
    }
  }

  _stopPlayback() {
    this.generation += 1;
    for (const node of this.sources) {
      node.onended = null;
      try {
        node.stop();
      } catch {
        /* already stopped */
      }
    }
    this.sources.clear();
    this.nextTime = 0;
  }
}
