# AI Voice Agent Website

Bright 3D animated website for the AI Voice Agent service. Built with Vanilla JS, Three.js, Vite and Express.

## Design Rules
- No gradients, no purple, no pill-shaped buttons
- No emoji icons, no m-dashes, no fake reviews or metrics
- No AI-stock photos or AI-stock copy
- No cursor animation, no fake customer count
- Bright cyan/blue/green theme on white surface

## File Structure
```
ai-voice-agent-website/
├── package.json
├── vite.config.js
├── server.js
├── index.html
├── data/
│   └── menu.json
├── public/
│   └── favicon.svg
├── src/
│   ├── main.js
│   ├── scene.js
│   ├── style.css
│   ├── recommend.js
│   ├── reviews.js
│   └── chat.js
├── dist/
└── README.md
```

## Setup

### Prerequisites
- Node.js 18+

### Install dependencies
```bash
npm install
```

### Development
Run Vite dev server and Express backend together:
```bash
npm run dev
```

Vite: http://localhost:5173
Express API: http://localhost:3000

### Build for production
```bash
npm run build
```

### Start production server
```bash
npm start
```

## API Routes
- `GET /api/menu` — Returns service plan data
- `POST /api/orders` — Accepts order object `{ plan, name, email, phone, message }`
- `GET /api/orders` — Lists all orders

## Features
- Three.js 3D floating sphere background scene with mouse parallax
- Bright 3D animated cards with hover lift and rotate effects
- Service plan grid with pricing and features
- Cart persistence via localStorage
- Quiz recommender (questions + weighted scoring)
- Customer reviews section
- Contact form with order submission to `/api/orders`
- Chat widget with quick-reply chips
- Privacy and Terms pages
- Scroll reveal animations
- Smooth anchor scrolling
- Mobile-first responsive breakpoints (480, 768, 1024, 1440)

## Pre-Launch Checklist
- [ ] Connect custom domain and update Caddy/proxy config
- [ ] Replace favicon.svg with final brand icon
- [ ] Review Privacy Policy and Terms content
- [ ] Replace example review content with real testimonials
- [ ] Configure DNS A record for domain
- [ ] Set up SSL/HTTPS
