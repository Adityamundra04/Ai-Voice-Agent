# Frontend Architecture

## Technology Stack

| Component | Version | Purpose |
|---|---|---|
| **Framework** | React 18.3.1 | UI library |
| **Build Tool** | Vite 5.2.0 | Dev server, bundling |
| **Language** | TypeScript 5.4.2 | Type safety |
| **Routing** | React Router DOM 7.18.5 | SPA routing |
| **3D Graphics** | Three.js 0.162.0, @react-three/fiber 8.15.16, @react-three/drei 9.102.4 | 3D backgrounds, orbs |
| **Animation** | Framer Motion 11.0.25, GSAP 3.12.5 | Transitions, scroll animations |
| **State** | React useState/useRef/useContext | Local + global auth state |
| **Styling** | CSS Variables + design-tokens.ts | Design system |

---

## Application Entry Point

```mermaid
flowchart TD
    main[main.jsx] --> Root[Root.jsx]
    Root --> Router[BrowserRouter]
    Root --> AuthProvider[AuthContext.Provider]
    Router --> Routes[Routes]
    Routes --> Home[/ → StartPage]
    Routes --> Project[/start-project → ProjectInquiry]
    Routes --> AppLive[/app/live → AppShell(mode=live)]
    Routes --> AppPTT[/app/ptt → AppShell(mode=ptt)]
    Routes --> AppKB[/app/kb → KnowledgeBase]
    Routes --> Fallback[* → Navigate to /]
    AppShell --> LiveCall[LiveCall.jsx]
    AppShell --> App[App.jsx]
```

**File: `frontend/src/main.jsx`**
```jsx
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <Root />
  </React.StrictMode>
);
```

**File: `frontend/src/Root.jsx`** - Defines all routes and wraps with `AuthProvider`.

---

## Routing System

| Route | Component | Auth Required | Description |
|---|---|---|---|
| `/` | `StartPage` | No | Marketing landing page |
| `/start-project` | `ProjectInquiry` | No | Contact form |
| `/app/live` | `LiveCall` | Yes (via AuthContext) | Live call dashboard (WebSocket) |
| `/app/ptt` | `App` | Yes | Push-to-talk test (REST) |
| `/app/kb` | `KnowledgeBase` | Yes | KB management + RAG testing |

**Navigation**: `AppShell` component provides mode tabs (Live Call / Push-to-Talk) for `/app/*` routes.

---

## Page Inventory

| Page/Route | File Location | Purpose | Key Components | API Connections |
|---|---|---|---|---|
| **Landing** | `components/StartPage.tsx` | Marketing, feature showcase | `Hero3D`, `Services`, `Showcase`, `Stats`, `CTA`, `Footer` | None |
| **Project Inquiry** | `components/ProjectInquiry.tsx` | Lead capture form | Form inputs, validation | `POST /api/orders` (legacy) |
| **Live Call** | `components/LiveCall.jsx` | Real-time voice dashboard | `VoiceVisualizer`, `LiveCallClient` (WS) | `WS /ws/browser`, `GET /api/kb` |
| **Push-to-Talk** | `App.jsx` | Single-turn voice test | `MicrophoneButton`, `VoiceVisualizer`, `Transcript`, `ChatHistory` | `POST /api/voice/process`, `GET /health` |
| **Knowledge Base** | `components/KnowledgeBase.tsx` | Document upload, search, RAG testing | File upload, search form, answer display | `GET/POST/DELETE /api/kb/*`, `POST /api/kb/answer` |
| **Login** | `components/Login.tsx` | Email OTP / Admin password | Form, toast notifications | `POST /api/auth/request-code`, `POST /api/auth/verify`, `POST /api/admin/login` |

---

## Component Hierarchy

```
Root (AuthProvider + BrowserRouter)
├── StartPage (landing)
│   ├── Hero3D (Three.js canvas)
│   ├── Services (pricing cards)
│   ├── Showcase (features)
│   ├── Stats (metrics)
│   ├── CTA (call to action)
│   └── Footer
├── ProjectInquiry
│   └── Form (name, email, phone, message)
├── AppShell (shared layout for /app/*)
│   ├── Mode Tabs (Live / PTT)
│   └── LiveCall | App | KnowledgeBase
│       ├── LiveCall (LiveCall.jsx)
│       │   ├── VoiceVisualizer (orb animation)
│       │   ├── LiveCallClient (WebSocket)
│       │   ├── Conversation log
│       │   └── Metrics panel
│       ├── App (Push-to-talk)
│       │   ├── MicrophoneButton
│       │   ├── VoiceVisualizer
│       │   ├── Transcript
│       │   └── ChatHistory
│       └── KnowledgeBase
│           ├── File upload (drag/drop)
│           ├── Document list
│           ├── Search interface
│           └── Answer display with citations
└── Login (modal/page)
    └── Email OTP / Admin password forms
```

---

## Key Components

### 1. VoiceVisualizer (`components/VoiceVisualizer.jsx`)
Animated orb reflecting call state:
- `idle` → pulsing
- `listening` / `user` → expanding rings
- `thinking` → rotating particles
- `agent` → speaking waves
- `waiting_owner` → pulsing with WhatsApp icon
- `ended` → faded

### 2. LiveCallClient (`services/liveCall.js`)
WebSocket client for real-time voice:
- Captures microphone via `AudioWorklet` (`pcm-capture-worklet.js`)
- Streams 16kHz PCM16 to `/ws/browser`
- Plays agent MP3 audio via `AudioContext.decodeAudioData`
- Handles interrupt (stops playback instantly)
- Sends `playback_done` when queue empty

### 3. MicrophoneButton (`components/MicrophoneButton.jsx`)
Push-to-talk button with visual states:
- `idle` → microphone icon
- `recording` → pulsing red, stop icon
- `processing` → spinner
- `playing` → speaker icon

### 4. KnowledgeBase (`components/KnowledgeBase.tsx`)
Full KB management UI:
- File upload with progress (XHR for progress events)
- Document list with status badges
- Search form → calls `/api/kb/answer`
- Answer display with citations, confidence, source evidence

### 5. AuthContext (`context/AuthContext.jsx`)
Global auth state management:
- JWT access/refresh tokens in localStorage
- Auto-refresh 5 min before expiry
- Organization switching
- WebSocket ticket generation for LiveCall

---

## State Management

| State | Location | Scope |
|---|---|---|
| **Auth tokens, user, org** | `AuthContext` | Global |
| **Call status, messages, metrics** | `LiveCall.jsx` `useState` | Component |
| **Push-to-talk state, transcript, history** | `App.jsx` `useState` | Component |
| **KB documents, search, answer** | `KnowledgeBase.tsx` `useState` | Component |
| **3D animation refs** | `Hero3D.tsx`, `VoiceVisualizer.jsx` | Component |

No Redux/Zustand - uses React built-in hooks + Context.

---

## API Communication Layer

### REST API (`services/voiceApi.js`)
```javascript
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || '';

export async function checkBackendHealth() { ... }
export async function processVoiceAudio(audioBlob, history, conversationId) { ... }
```
- Used by Push-to-talk dashboard (`App.jsx`)
- Single-turn: records audio → POST `/api/voice/process` → plays response

### WebSocket (`services/liveCall.js`)
```javascript
export class LiveCallClient {
  constructor({ phoneSim, relay, onEvent }) { ... }
  async start() { ... }  // Connects to /ws/browser
  interrupt() { ... }     // Sends interrupt, stops playback
  stop() { ... }          // Cleans up audio contexts
}
```
- Used by Live Call dashboard (`LiveCall.jsx`)
- Streaming: continuous mic → WS → agent audio stream back

### Authenticated Fetch Pattern
```javascript
const response = await fetch(`${API_BASE}/api/kb`, {
  headers: { 'Authorization': `Bearer ${accessToken}` }
});
```
All API calls include Bearer token from `AuthContext`.

---

## Authentication Flow

```mermaid
sequenceDiagram
    participant User
    participant Login as Login.tsx
    participant Auth as AuthContext
    participant API as Backend API

    User->>Login: Enters email
    Login->>API: POST /api/auth/request-code {email}
    API-->>Login: {success: true}
    User->>Login: Enters 6-digit code
    Login->>API: POST /api/auth/verify {email, code}
    API-->>Login: {token: "jwt..."}
    Login->>Auth: setAccessToken(token)
    Auth->>Auth: Decode JWT → user_id, role
    Auth->>Auth: scheduleRefresh(token)
    Auth->>Auth: fetchOrganizations()
    Auth->>localStorage: Persist tokens
    Auth-->>App: isAuthenticated = true
```

### Token Structure
```json
{
  "uid": "user-uuid",
  "role": "owner|admin|staff",
  "email": "user@example.com",
  "exp": 1734567890
}
```
Signed with HMAC-SHA256 using `SECRET_KEY`.

---

## Form Handling & Validation

| Form | Validation | Library |
|---|---|---|
| **Login (OTP)** | Email format, 6-digit code | Native HTML5 + custom |
| **Project Inquiry** | Required fields, email, phone | Native |
| **KB Upload** | File type (PDF/TXT/MD/CSV), ≤10MB | Custom in component |
| **Settings** | Phone format, hours format, tool names | Pydantic (backend) |
| **Business Profile** | Hours format, phone numbers, service names | Pydantic (backend) |

Frontend does basic validation; backend is source of truth (Pydantic models).

---

## UI Libraries & Styling

### Design System (`design-tokens.ts`)
```typescript
export const tokens = {
  colors: { ink, paper, lilac, coral, blue, lime, lav, sun, ... },
  typography: { fontDisplay, fontBody, display, body, bodyMedium },
  spacing: { xs: '4px', sm: '8px', md: '16px', ... },
  radius: { sm: '8px', md: '16px', lg: '24px', ... },
  shadows: { soft, medium, strong, inner },
  transitions: { fast, normal, slow, spring },
  breakpoints: { sm: '390px', md: '768px', lg: '1440px' },
  zIndex: { base: 1, canvas: 10, ui: 100, cursor: 9999 }
};
```
Exported as CSS variables in `index.css`:
```css
:root {
  --ink: #0E0E12;
  --coral: #FF5C39;
  --bg: #FFFCF7;
  --font-display: "Clash Display", "Space Grotesk", system-ui, sans-serif;
  ...
}
```

### Component Classes (Utility-like)
- `.glass-card` - frosted glass effect
- `.vv-btn`, `.vv-btn--primary`, `.vv-btn--ghost`, `.vv-btn--outline`
- `.btn-3d` - 3D button effect
- `.gradient-text` - coral-to-blue gradient

---

## Animation Implementation

| Animation | Library | Usage |
|---|---|---|
| **Page transitions** | Framer Motion | `AnimatePresence` + `motion.div` |
| **Scroll reveal** | Framer Motion | `useScroll` + `useTransform` |
| **Orb animation** | CSS @keyframes + React state | `VoiceVisualizer.jsx` |
| **Floating particles** | CSS @keyframes | `StartPage.tsx`, `LiveCall.jsx` |
| **3D scene** | @react-three/fiber + drei | `Hero3D.tsx`, `ScrollStoryCanvas.tsx` |
| **Micro-interactions** | GSAP | Button hover, card lift |

---

## Responsive Design

| Breakpoint | Width | Usage |
|---|---|---|
| `sm` | 390px | Mobile |
| `md` | 768px | Tablet |
| `lg` | 1440px | Desktop |
| `xl` | 1920px | Large desktop |

CSS uses `clamp()` for fluid typography and spacing.

---

## Error Handling & Loading States

| Scenario | Handling |
|---|---|
| **Backend offline** | `checkBackendHealth()` on mount, shows banner |
| **Mic permission denied** | Catch `NotAllowedError`, show instruction |
| **WS connection failed** | Show error, retry button |
| **API error** | Parse backend error format, show toast |
| **Upload progress** | XHR `progress` event, visual progress bar |
| **TTS playback error** | Catch, fallback to text display |

---

## Identified Issues

| Issue | Location | Impact |
|---|---|---|
| **Hardcoded `DEMO_USER_ID`** | `KnowledgeBase.tsx:4` | KB only works for demo user |
| **No TypeScript strict mode** | `tsconfig.json` | `any` types in components |
| **Legacy REST voice API** | `voiceApi.js` + `App.jsx` | Duplicate of WS functionality |
| **No test files** | `frontend/` | No unit/integration tests |
| **Large bundle (Three.js)** | `Hero3D.tsx` | Slow initial load on mobile |
| **No error boundary** | App root | Uncaught errors crash entire app |