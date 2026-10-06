// Runs in the audio thread: converts microphone audio (usually 48 kHz float)
// to 16 kHz mono PCM16 and posts 512-sample (32 ms) frames to the page.
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.carry = new Float32Array(0);
    this.pos = 0;
    this.out = new Float32Array(512);
    this.n = 0;
  }

  process(inputs) {
    const input = inputs[0] && inputs[0][0];
    if (!input) return true;
    const data = new Float32Array(this.carry.length + input.length);
    data.set(this.carry);
    data.set(input, this.carry.length);

    let pos = this.pos;
    while (pos + 1 < data.length) {
      // average the samples this output sample covers (simple anti-aliasing)
      const start = Math.floor(pos);
      const end = Math.min(data.length - 1, Math.floor(pos + this.ratio));
      let sum = 0;
      for (let i = start; i <= end; i++) sum += data[i];
      this.out[this.n++] = sum / (end - start + 1);
      pos += this.ratio;
      if (this.n === 512) {
        const pcm = new Int16Array(512);
        for (let k = 0; k < 512; k++) {
          const s = Math.max(-1, Math.min(1, this.out[k]));
          pcm[k] = s < 0 ? s * 0x8000 : s * 0x7fff;
        }
        this.port.postMessage(pcm.buffer, [pcm.buffer]);
        this.n = 0;
      }
    }
    const keep = Math.floor(pos);
    this.carry = data.slice(keep);
    this.pos = pos - keep;
    return true;
  }
}

registerProcessor('pcm-capture', PcmCapture);
