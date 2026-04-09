"""Event-driven message bus for inter-agent communication."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any, Callable, Coroutine

EventHandler = Callable[..., Coroutine[Any, Any, None]]


class MessageBus:
    """Async pub/sub message bus for agent coordination."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._history: list[dict[str, Any]] = []

    def subscribe(self, event: str, handler: EventHandler) -> None:
        self._handlers[event].append(handler)

    def unsubscribe(self, event: str, handler: EventHandler) -> None:
        self._handlers[event] = [h for h in self._handlers[event] if h is not handler]

    async def publish(self, event: str, **data: Any) -> None:
        record = {"event": event, **data}
        self._history.append(record)
        tasks = [handler(**data) for handler in self._handlers.get(event, [])]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    @property
    def history(self) -> list[dict[str, Any]]:
        return list(self._history)

    def clear(self) -> None:
        self._history.clear()


bus = MessageBus()
