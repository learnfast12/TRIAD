"""In-process async pub/sub event bus for live Server-Sent Events (SSE) transparency."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


class OrchestrationEventBus:
    """Broadcasts genuine persisted workflow transitions to active SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    def subscribe(self, event_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers[event_id].add(queue)
        return queue

    def unsubscribe(self, event_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subscribers.get(event_id)
        if subs and queue in subs:
            subs.remove(queue)
            if not subs:
                self._subscribers.pop(event_id, None)

    async def publish(self, event_id: str, event_type: str, payload: dict[str, Any]) -> None:
        subs = list(self._subscribers.get(event_id, ()))
        if not subs:
            return
        envelope = {
            "type": event_type,
            "event_id": event_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        for q in subs:
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(envelope)
            except asyncio.QueueFull:
                pass


event_bus = OrchestrationEventBus()
