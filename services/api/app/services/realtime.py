"""In-process WebSocket hub.

Services publish events after their transaction commits; connected dashboards and
responder apps receive them immediately. Single-process by design (modular
monolith); for multiple API replicas put Postgres LISTEN/NOTIFY or Redis pub/sub
behind `publish` - clients already fall back to polling when the socket drops.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

from app.core.timeutil import iso, utcnow

log = logging.getLogger("disasteros.realtime")


@dataclass(eq=False)
class Client:
    ws: WebSocket
    channel: str  # "command" | "responders"
    user_id: str
    responder_id: str | None = None
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=500))


class RealtimeHub:
    def __init__(self) -> None:
        self.clients: set[Client] = set()
        self._seq = itertools.count(1)
        self.loop: asyncio.AbstractEventLoop | None = None
        self.sent = 0

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def register(self, client: Client) -> None:
        self.clients.add(client)

    def unregister(self, client: Client) -> None:
        self.clients.discard(client)

    def publish(
        self,
        event_type: str,
        data: dict[str, Any],
        channels: tuple[str, ...] = ("command",),
        responder_id: str | None = None,
    ) -> None:
        """Thread-safe: callable from sync request handlers."""
        message = json.dumps(
            {"type": event_type, "seq": next(self._seq), "ts": iso(utcnow()), "data": data}, default=str
        )
        for c in list(self.clients):
            if c.channel not in channels:
                continue
            if c.channel == "responders" and responder_id is not None and c.responder_id != responder_id:
                continue
            self._enqueue(c, message)

    def _enqueue(self, client: Client, message: str) -> None:
        def put() -> None:
            try:
                client.queue.put_nowait(message)
            except asyncio.QueueFull:
                # A slow client: drop it; it will reconnect and resync (or poll).
                self.unregister(client)

        if self.loop and self.loop.is_running():
            try:
                running = asyncio.get_running_loop()
            except RuntimeError:
                running = None
            if running is self.loop:
                put()
            else:
                self.loop.call_soon_threadsafe(put)
        else:
            put()

    async def pump(self, client: Client) -> None:
        while True:
            message = await client.queue.get()
            await client.ws.send_text(message)
            self.sent += 1

    @property
    def stats(self) -> dict[str, int]:
        return {
            "command": sum(1 for c in self.clients if c.channel == "command"),
            "responders": sum(1 for c in self.clients if c.channel == "responders"),
            "sent": self.sent,
        }


hub = RealtimeHub()
