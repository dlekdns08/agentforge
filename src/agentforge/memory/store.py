"""Persistent memory store using SQLite for agent context retrieval."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import aiosqlite

from agentforge.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    content TEXT NOT NULL,
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    relevance_score REAL DEFAULT 0.0
);
CREATE INDEX IF NOT EXISTS idx_memories_agent ON memories(agent_name);
CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id);
"""


class MemoryStore:
    """SQLite-backed memory for persistent agent context."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.db_path
        self._initialized = False

    async def _ensure_db(self) -> None:
        if self._initialized:
            return
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(SCHEMA)
            await db.commit()
        self._initialized = True

    async def store(
        self,
        agent_name: str,
        content: str,
        category: str = "general",
        metadata: dict[str, Any] | None = None,
    ) -> int:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "INSERT INTO memories (agent_name, category, content, metadata, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    agent_name,
                    category,
                    content,
                    json.dumps(metadata or {}),
                    datetime.now().isoformat(),
                ),
            )
            await db.commit()
            return cursor.lastrowid  # type: ignore[return-value]

    async def search(
        self,
        query: str,
        agent_name: str | None = None,
        category: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Keyword-based memory search (simple LIKE matching)."""
        await self._ensure_db()
        conditions = ["content LIKE ?"]
        params: list[Any] = [f"%{query}%"]

        if agent_name:
            conditions.append("agent_name = ?")
            params.append(agent_name)
        if category:
            conditions.append("category = ?")
            params.append(category)

        sql = (
            f"SELECT id, agent_name, category, content, metadata, created_at "
            f"FROM memories WHERE {' AND '.join(conditions)} "
            f"ORDER BY created_at DESC LIMIT ?"
        )
        params.append(limit)

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(sql, params)
            rows = await cursor.fetchall()
            return [
                {
                    "id": row["id"],
                    "agent_name": row["agent_name"],
                    "category": row["category"],
                    "content": row["content"],
                    "metadata": json.loads(row["metadata"]),
                    "created_at": row["created_at"],
                }
                for row in rows
            ]

    async def save_conversation(
        self, session_id: str, agent_name: str, role: str, content: str
    ) -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO conversations (session_id, agent_name, role, content, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (session_id, agent_name, role, content, datetime.now().isoformat()),
            )
            await db.commit()

    async def get_conversation(
        self, session_id: str, limit: int = 50
    ) -> list[dict[str, str]]:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT role, content, created_at FROM conversations "
                "WHERE session_id = ? ORDER BY created_at ASC LIMIT ?",
                (session_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def clear(self, agent_name: str | None = None) -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self.db_path) as db:
            if agent_name:
                await db.execute("DELETE FROM memories WHERE agent_name = ?", (agent_name,))
            else:
                await db.execute("DELETE FROM memories")
            await db.commit()
