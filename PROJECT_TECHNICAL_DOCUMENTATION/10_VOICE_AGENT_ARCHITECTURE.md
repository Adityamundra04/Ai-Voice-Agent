# Voice Agent Architecture

## Overview

The voice agent handles real-time phone conversations with sub-second latency. It integrates Twilio media streams, Silero VAD, Groq Whisper STT, GPT-OSS LLM, and Edge/Google TTS in a streaming pipeline.

---

## Complete Call Lifecycle

```mermaid
sequenceDiagram
    participant Caller
    participant Twilio
    participant Webhook as /telephony/twilio/incoming
    participant WS as /ws/telephony/twilio/{token}
    participant PB as PhoneBridge
    participant VS as VoiceSession
    participant VAD as Silero VAD
    participant STT as Groq Whisper
    participant LLM as Groq GPT-OSS
    participant TTS as Edge TTS
    participant RH as RelayHub
    participant WA as Twilio WhatsApp
    participant Owner

    %% Call Setup
    Caller->>Twilio: Dials Twilio number
    Twilio->>Webhook: POST (From, To, CallSid)
    Webhook->>Twilio: TwiML <Connect><Stream url=wss://...>
    Twilio->>WS: WebSocket connected
    WS->>PB: PhoneBridge.run()
    PB->>VS: VoiceSession.start()
    VS->>Caller: Greeting (cached TTS)

    %% Conversation Loop
    loop Each Turn
        Caller->>Twilio: Speaks
        Twilio->>WS: Media frames (base64 μ-law)
        WS->>PB: _to_pipeline() → 16kHz float32
        PB->>VS: on_audio(pcm)
        VS->>VAD: segmenter.push(audio)
        VAD-->>VS: SpeechEnd event
        
        VS->>STT: transcribe(utterance_audio)
        STT-->>VS: Text transcript
        VS->>VS: Detect language (hi/en)
        
        alt Relay Mode (Default)
            VS->>RH: Send caller text to owner
            RH->>WA: POST WhatsApp message
            WA->>Owner: WhatsApp notification
            VS->>Caller: "One moment..." (waiting line)
            
            Owner->>WA: Types reply
            WA->>Webhook: POST /webhooks/twilio-whatsapp
            Webhook->>RH: handle_owner_message()
            RH->>VS: on_owner_message(text)
            VS->>LLM: Rephrase (if RELAY_REPHRASE=true)
            LLM-->>VS: Natural sentence
            VS->>TTS: Synthesize
            TTS-->>VS: MP3 audio
            VS->>PB: _from_session(audio)
            PB->>WS: Media frames (μ-law)
            WS->>Twilio: Audio stream
            Twilio->>Caller: Hears reply
            
        else Business Mode
            VS->>RAG: hybrid_search(query)
            RAG-->>VS: Chunks + scores
            VS->>LLM: Generate with context
            LLM-->>VS: Streaming tokens
            VS->>TTS: Synthesize per sentence
            TTS-->>VS: MP3 per sentence
            VS->>PB: Audio chunks
            PB->>WS: Media frames
            WS->>Twilio: Audio stream
            Twilio->>Caller: Hears answer
        end
    end

    %% Call End
    alt Caller hangs up
        Caller->>Twilio: Hangs up
        Twilio->>WS: Stop event
        WS->>PB: Close
        PB->>VS: close()
        VS->>DB: Save call, turns, metrics, cost
    else Owner sends /end
        Owner->>WA: "/end"
        WA->>Webhook: ...
        Webhook->>RH->>VS: on_owner_message("/end")
        VS->>Caller: Goodbye (TTS)
        VS->>PB: call_ended
    end
```

---

## Components

### 1. Twilio Incoming Webhook (`backend/routes/telephony.py:34`)

```python
@router.post("/telephony/twilio/incoming")
async def twilio_incoming(request: Request):
    form = await request.form()
    params = {k: str(v) for k, v in form.items()}
    
    # Verify Twilio signature
    expected = twilio_signature(settings.TWILIO_AUTH_TOKEN, public_url(request), params)
    if not hmac.compare_digest(expected, request.headers.get("X-Twilio-Signature", "")):
        return Response(status_code=403)
    
    caller, called = params.get("From", ""), params.get("To", "")
    twiml = f'<Response><Connect><Stream url="{stream_url("twilio")}">'
    twiml += f'<Parameter name="from" value="{caller}"/><Parameter name="to" value="{called}"/></Stream></Connect></Response>'
    return Response(twiml, media_type="text/xml")
```

**Key Points**:
- Validates `X-Twilio-Signature` using HMAC-SHA1
- Uses `PUBLIC_BASE_URL` for correct webhook URL behind proxy
- Returns TwiML connecting to media stream WebSocket
- Passes `from`/`to` as stream parameters

### 2. Media Stream WebSocket (`backend/routes/telephony.py:51`)

```python
@router.websocket("/ws/telephony/{provider}/{token}")
async def phone_stream(ws: WebSocket, provider: str, token: str):
    if provider not in PROVIDERS or not hmac.compare_digest(token, stream_token()):
        await ws.close(code=1008)
        return
    await ws.accept()
    await PhoneBridge(ws, provider).run()
```

**Token**: HMAC-SHA256 of `SECRET_KEY` + `"telephony-stream"` (32 chars)

### 3. PhoneBridge (`backend/services/telephony.py:35`)

Handles provider-specific media protocol:

| Aspect | Twilio | Exotel |
|---|---|---|
| **Audio Format** | 8kHz μ-law | 8kHz 16-bit PCM |
| **Start Event** | `streamSid`, `callSid` | `stream_sid`, `call_sid` |
| **Media Event** | `media.payload` (base64) | `media.payload` (base64) |
| **Mark Event** | `mark.name` | `mark.name` |
| **Outbound Audio** | μ-law, 160 samples/chunk | PCM16, 3200 bytes/chunk |

**Audio Conversion** (`telephony.py:90-93`):
```python
def _to_pipeline(self, payload: str) -> bytes:
    raw = base64.b64decode(payload)
    if self.provider == "twilio":
        pcm8 = audio_mod.mulaw_decode(raw)
    else:
        pcm8 = np.frombuffer(raw, dtype="<i2")
    # Resample 8kHz → 16kHz, normalize to float32
    return float_to_pcm16(resample(pcm8.astype(np.float32) / 32768.0, 8000, SAMPLE_RATE))
```

### 4. VoiceSession (`backend/pipeline/session.py:73`)

**Core State Machine**:
```
SCREENING → (relay) WAITING_OWNER → SPEAKING_REPLY → WAITING_CALLER → ...
         → (business) ASSISTANT → (tool-calling) → ...
         → ENDED
```

**Key Methods**:
- `start()`: Greeting, register with relay hub, start max-duration timer
- `on_audio(pcm)`: VAD → on utterance end → `_handle_turn()`
- `_handle_turn(audio)`: STT → language detect → relay OR business OR LLM
- `on_owner_message(text)`: Called by RelayHub from webhook
- `_speak_llm()`: Stream LLM → sentence split → TTS → send audio
- `_speak_fixed(text)`: Cached TTS for fixed phrases
- `interrupt()`: Cancel current speech, send `clear` to Twilio
- `close()`: Save call record, unregister from relay

### 5. VAD (Voice Activity Detection) (`backend/pipeline/vad.py`)

**Silero VAD (ONNX)**:
```python
class SileroVAD:
    def __init__(self, model_path="backend/pipeline/models/silero_vad.onnx"):
        self.session = ort.InferenceSession(model_path)
    
    def __call__(self, audio: np.ndarray) -> float:
        # Returns speech probability [0,1]
```

**Segmenter** (`vad.py:VADSegmenter`):
- Buffers audio frames
- Runs VAD every 96ms (1536 samples at 16kHz)
- Tracks speech/silence duration
- Emits `SpeechStart` and `SpeechEnd` events
- Configurable thresholds:
  ```python
  VAD_THRESHOLD=0.5      # Speech probability threshold
  VAD_START_SECS=0.2     # Min speech to trigger start
  VAD_STOP_SECS=0.6      # Silence to end turn
  VAD_MIN_UTTERANCE_SECS=0.3
  VAD_MAX_UTTERANCE_SECS=15.0
  ```

**Energy Fallback** (if ONNX model missing):
```python
def energy_vad(audio: np.ndarray) -> float:
    rms = np.sqrt(np.mean(audio**2))
    return min(1.0, rms * 10)  # Simple threshold
```

### 6. RelayHub (`backend/pipeline/relay.py:31`)

**Responsibilities**:
- Track active calls per owner
- Format caller messages for WhatsApp
- Route owner replies to correct call
- Handle owner commands (`/book`, `/msg`, `/end`, `/transfer`)

**Message Format to Owner**:
```python
# First turn (screening)
'📞 Call #{call_id}{caller_label}: caller says:\n"{text}"\n\n{HELP}'

# Subsequent turns
'#{call_id} caller: "{text}"'
```

**Owner Commands**:
| Command | Action |
|---|---|
| `/book kal 4pm` | Book appointment |
| `/msg` | Take message, end call |
| `/end` | End call politely |
| `/transfer` | Transfer to phone |
| `/help` | Show command list |

### 7. Fixed Phrases (Cached TTS) (`backend/pipeline/prompts.py`)

| Phrase | Hindi | English |
|---|---|---|
| **Greeting** | `नमस्ते! मैं {agent} हूँ, {owner} की AI असिस्टेंट...` | `Hello! I'm {agent}, {owner}'s AI assistant...` |
| **Waiting** | `एक मिनट, मैं {owner} को आपका मैसेज भेज रही हूँ।` | `One moment, I'm passing your message to {owner}.` |
| **Ack** | `जी, मैंने उन्हें बता दिया है।` | `Okay, I've passed that on.` |
| **Message Taken** | `{owner} अभी उपलब्ध नहीं हैं...` | `{owner} isn't available right now...` |
| **Goodbye** | `कॉल करने के लिए धन्यवाद। नमस्ते।` | `Thank you for calling. Goodbye!` |
| **Transfer** | `एक पल रुकिए, मैं आपकी कॉल {owner} को जोड़ रही हूँ।` | `Please hold, I'm putting you through to {owner}.` |
| **Time Up** | `माफ़ कीजिए, कॉल का समय पूरा हो गया...` | `Sorry, we're out of time...` |
| **Blocked** | `माफ़ कीजिए, {owner} अभी कॉल नहीं ले सकते।` | `Sorry, {owner} is not taking calls right now.` |
| **VIP Greeting** | `नमस्ते {name} जी! ... मैंने {owner} को बता दिया है...` | `Hello {name}! ... I've let {owner} know you're calling.` |

---

## Audio Pipeline Details

### Sample Rates & Formats
| Stage | Sample Rate | Format |
|---|---|---|
| **Pipeline Internal** | 16kHz | float32 [-1, 1] |
| **Twilio Inbound** | 8kHz | μ-law (base64) |
| **Twilio Outbound** | 8kHz | μ-law (base64) |
| **Browser WS** | 16kHz | PCM16 (binary) |
| **TTS Output** | 24/48kHz | MP3 |
| **Phone Output** | 8kHz | PCM16 → μ-law |

### Resampling (`backend/pipeline/audio.py:19`)
```python
def resample(x: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    if src_rate == dst_rate: return x
    n_out = max(1, int(round(len(x) * dst_rate / src_rate)))
    positions = np.linspace(0, len(x) - 1, n_out)
    return np.interp(positions, np.arange(len(x)), x).astype(np.float32)
```

### μ-law Encoding/Decoding (`audio.py:55-72`)
```python
def mulaw_decode(data: bytes) -> np.ndarray:
    u = ~np.frombuffer(data, dtype=np.uint8)
    sign = u & 0x80
    exponent = (u >> 4) & 0x07
    mantissa = u & 0x0F
    magnitude = (((mantissa.astype(np.int32) << 3) + 0x84) << exponent) - 0x84
    return np.where(sign != 0, -magnitude, magnitude).astype(np.int16)

def mulaw_encode(samples: np.ndarray) -> bytes:
    x = samples.astype(np.int32)
    sign = np.where(x < 0, 0x80, 0)
    x = np.minimum(np.abs(x), 32635) + 0x84
    exponent = np.floor(np.log2(np.maximum(x >> 7, 1))).astype(np.int32)
    mantissa = (x >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa) & 0xFF).astype(np.uint8).tobytes()
```

### MP3 → PCM16 for Phone (`audio.py:75`)
```python
def decode_to_pcm16(audio: bytes, sample_rate: int = 8000) -> bytes:
    import miniaudio
    decoded = miniaudio.decode(audio, output_format=miniaudio.SampleFormat.SIGNED16,
                               nchannels=1, sample_rate=sample_rate)
    return decoded.samples.tobytes()
```

---

## Call State Management

### VoiceSession State (`pipeline/session.py:128`)
```python
self.state = "SCREENING" if self.relay else "ASSISTANT"
# States: SCREENING, WAITING_OWNER, SPEAKING_REPLY, WAITING_CALLER, TAKING_MESSAGE, ENDED
```

### Timeout Handling
```python
def _restart_timeout(self):
    self._cancel_timeout()
    self.timeout_task = asyncio.create_task(self._timeout_after(self.profile.relay_timeout_s))

async def _timeout_after(self, seconds):
    await asyncio.sleep(seconds)
    if self.state == "WAITING_OWNER" and not self.ended:
        await self._take_message("timeout")
```

### Barge-in (Interruption)
```python
async def interrupt(self):
    was_active = self.agent_speaking or self._busy()
    await self._cancel_response()
    self.agent_speaking = False
    if was_active:
        self.barge_ins += 1
        await self.send({"type": "interrupt"})
```

---

## Configuration (`.env`)

### Telephony
```env
TWILIO_ACCOUNT_SID=ACxxx
TWILIO_AUTH_TOKEN=xxx
TWILIO_PHONE_NUMBER=+1xxx
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
TWILIO_SMS_FROM=+1xxx
```

### Voice Pipeline
```env
VAD_MODEL_PATH=backend/pipeline/models/silero_vad.onnx
VAD_THRESHOLD=0.5
VAD_START_SECS=0.2
VAD_STOP_SECS=0.6
VAD_MIN_UTTERANCE_SECS=0.3
VAD_MAX_UTTERANCE_SECS=15.0
PHONE_SIM=false
```

### Relay
```env
RELAY_CHANNEL=twilio_whatsapp
RELAY_TIMEOUT_SECS=30
RELAY_ENABLED=true
RELAY_REPHRASE=true
SPAM_CHECK=true
VIP_AUTO_TRANSFER=false
```

### Limits
```env
MAX_CALL_SECS=300
CALLER_RATE_LIMIT=5  # per 10 min per account
```

---

## Metrics & Observability

### Latency Breakdown (`metrics/timing.py`)
```python
class StageTimer:
    def record(self, stage: str, ms: float):
        self._stages[stage].append(ms)
    
    def summary(self) -> dict:
        return {stage: {"p50": p50, "p95": p95} for stage, vals in self._stages.items()}
```

**Tracked Stages**: `stt`, `llm_ttft`, `tts`, `first_audio`, `tts_first`

### Cost Tracking (`metrics/cost.py`)
```python
def call_cost_inr(usage: CallUsage) -> float:
    stt_cost = usage.stt_seconds * 0.01      # ~₹0.01/sec
    llm_cost = usage.llm_tokens * 0.008      # ~₹0.008/token
    tts_cost = usage.tts_chars * 0.0001      # ~₹0.0001/char (OpenAI)
    twilio_cost = usage.telephony_minutes * 1.0  # ~₹1/min
    msg_cost = usage.messages * 0.5           # ~₹0.50/msg
    return (stt_cost + llm_cost + tts_cost + twilio_cost + msg_cost) * USD_TO_INR
```

---

## Identified Issues

| Issue | Impact | Location |
|---|---|---|
| **No call recording** | `recording_url` column unused | `telephony.py`, `session.py` |
| **Exotel webhook missing** | Only Twilio implemented | `routes/telephony.py` |
| **No HNSW index** | Vector search O(n) in Python | Migration 0004 commented |
| **Single TTS voice per language** | No voice variety | `config.py:voice_for()` |
| **No WebSocket heartbeat** | Long calls may timeout | `stream.py`, `telephony.py` |
| **Rate limit in-memory** | Resets on restart, not distributed | `accounts/limits.py` |