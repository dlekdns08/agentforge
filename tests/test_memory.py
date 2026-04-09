"""Tests for memory store."""

import tempfile
from pathlib import Path

import pytest

from agentforge.memory.store import MemoryStore


@pytest.fixture
def store():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield MemoryStore(db_path=Path(tmpdir) / "test.db")


@pytest.mark.asyncio
async def test_store_and_search(store):
    await store.store("agent1", "Python is a programming language", category="facts")
    results = await store.search("Python", agent_name="agent1")
    assert len(results) == 1
    assert "Python" in results[0]["content"]


@pytest.mark.asyncio
async def test_search_no_results(store):
    await store.store("agent1", "Hello world")
    results = await store.search("nonexistent")
    assert len(results) == 0


@pytest.mark.asyncio
async def test_conversation_history(store):
    await store.save_conversation("s1", "agent1", "user", "hello")
    await store.save_conversation("s1", "agent1", "assistant", "hi there")
    history = await store.get_conversation("s1")
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"


@pytest.mark.asyncio
async def test_clear_by_agent(store):
    await store.store("agent1", "memory 1")
    await store.store("agent2", "memory 2")
    await store.clear(agent_name="agent1")

    r1 = await store.search("memory", agent_name="agent1")
    r2 = await store.search("memory", agent_name="agent2")
    assert len(r1) == 0
    assert len(r2) == 1
