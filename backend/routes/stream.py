"""
WS /ws/browser: live streaming conversation with the browser test client.

Client -> server: binary frames of 16 kHz mono PCM16 (any length, 512 samples typical);
                  JSON text {"type": "playback_done"} or {"type": "interrupt"}.
Server -> client: JSON {"type": ready | user_speaking | thinking | transcript | agent_text |
                  audio | metrics | interrupt | agent_done | ignored | error, ...}.
Query ?phone=true simulates an 8 kHz phone line; ?relay=false makes the agent answer by itself
(no relay to the owner's WhatsApp).
"""

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.pipeline.session import VoiceSession

logger = logging.getLogger("ai_voice_agent.stream")
router = APIRouter()


@router.websocket("/ws/browser")
async def browser_stream(ws: WebSocket, phone: bool = False, relay: bool = True):
    await ws.accept()
    lock = asyncio.Lock()  # one writer at a time on the socket

    async def send(message: dict) -> None:
        async with lock:
            try:
                await ws.send_json(message)
            except Exception:  # client already gone
                pass

    session = VoiceSession(send, phone_sim=phone or None, relay=None if relay else False)
    await session.start()
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            if message.get("bytes"):
                await session.on_audio(message["bytes"])
            elif message.get("text"):
                try:
                    await session.on_control(json.loads(message["text"]))
                except json.JSONDecodeError:
                    pass
    except WebSocketDisconnect:
        pass
    finally:
        await session.close()
