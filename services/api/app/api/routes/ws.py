"""WebSocket channels. Auth is the first message ({"type": "AUTH", "token": ...}) so tokens never
appear in URLs or proxy logs. Clients reconnect with backoff and fall back to polling."""

from __future__ import annotations

import asyncio
import contextlib
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi import HTTPException as FastAPIHTTPException

from app.api.deps import user_from_token
from app.db.base import SessionLocal
from app.services.realtime import Client, hub

router = APIRouter()
CLOSE_UNAUTHORIZED = 4401
CLOSE_FORBIDDEN = 4403


async def _serve(ws: WebSocket, channel: str, roles: tuple[str, ...]) -> None:
    await ws.accept()
    try:
        raw = await asyncio.wait_for(ws.receive_text(), timeout=10)
        msg = json.loads(raw)
        token = msg.get("token") if isinstance(msg, dict) and msg.get("type") == "AUTH" else None
        if not token:
            await ws.close(code=CLOSE_UNAUTHORIZED)
            return
        db = SessionLocal()
        try:
            user = user_from_token(db, str(token))
        finally:
            db.close()
    except (TimeoutError, ValueError, WebSocketDisconnect, FastAPIHTTPException):
        with contextlib.suppress(Exception):
            await ws.close(code=CLOSE_UNAUTHORIZED)
        return
    if user.role not in roles:
        await ws.close(code=CLOSE_FORBIDDEN)
        return
    hub.attach_loop(asyncio.get_running_loop())
    client = Client(ws=ws, channel=channel, user_id=user.id, responder_id=user.responder_id)
    hub.register(client)
    await ws.send_text(json.dumps({"type": "READY", "seq": 0, "data": {"channel": channel, "user": user.name}}))
    pump = asyncio.create_task(hub.pump(client))
    try:
        while True:
            text = await ws.receive_text()
            if text == '{"type":"PING"}' or '"PING"' in text:
                await ws.send_text('{"type":"PONG"}')
    except WebSocketDisconnect:
        pass
    finally:
        hub.unregister(client)
        pump.cancel()


@router.websocket("/ws/command")
async def ws_command(ws: WebSocket) -> None:
    await _serve(ws, "command", ("COMMAND_CENTER", "ADMIN"))


@router.websocket("/ws/responders")
async def ws_responders(ws: WebSocket) -> None:
    await _serve(ws, "responders", ("RESPONDER", "COMMAND_CENTER", "ADMIN"))
