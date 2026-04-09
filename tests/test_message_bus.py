"""Tests for the message bus."""

import asyncio

import pytest

from agentforge.message_bus import MessageBus


@pytest.fixture
def bus():
    return MessageBus()


@pytest.mark.asyncio
async def test_publish_subscribe(bus):
    received = []

    async def handler(value: str, **_):
        received.append(value)

    bus.subscribe("test.event", handler)
    await bus.publish("test.event", value="hello")

    assert received == ["hello"]


@pytest.mark.asyncio
async def test_unsubscribe(bus):
    received = []

    async def handler(**_):
        received.append(1)

    bus.subscribe("test.event", handler)
    bus.unsubscribe("test.event", handler)
    await bus.publish("test.event")

    assert received == []


@pytest.mark.asyncio
async def test_history(bus):
    await bus.publish("event.a", data=1)
    await bus.publish("event.b", data=2)

    assert len(bus.history) == 2
    assert bus.history[0]["event"] == "event.a"


@pytest.mark.asyncio
async def test_multiple_handlers(bus):
    results = []

    async def h1(val: int, **_):
        results.append(val * 2)

    async def h2(val: int, **_):
        results.append(val * 3)

    bus.subscribe("calc", h1)
    bus.subscribe("calc", h2)
    await bus.publish("calc", val=5)

    assert sorted(results) == [10, 15]
