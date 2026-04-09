"""Core data models for AgentForge."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class AgentStatus(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    REFLECTING = "reflecting"
    WAITING = "waiting"
    ERROR = "error"
    DONE = "done"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Message(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    role: Role
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.now)

    def __str__(self) -> str:
        return f"[{self.role.value}] {self.content[:80]}"


class ToolCall(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    error: str | None = None
    duration_ms: float | None = None


class Finding(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    agent_name: str
    category: str
    title: str
    description: str
    severity: Severity = Severity.INFO
    location: str | None = None
    suggestion: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class TaskRequest(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    prompt: str
    context: dict[str, Any] = Field(default_factory=dict)
    target_agent: str | None = None
    parent_task_id: str | None = None
    created_at: datetime = Field(default_factory=datetime.now)


class TaskResult(BaseModel):
    task_id: str
    agent_name: str
    status: AgentStatus
    output: str = ""
    findings: list[Finding] = Field(default_factory=list)
    tool_calls: list[ToolCall] = Field(default_factory=list)
    subtask_results: list[TaskResult] = Field(default_factory=list)
    duration_ms: float = 0.0
    tokens_used: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def success(self) -> bool:
        return self.status == AgentStatus.DONE


class AgentConfig(BaseModel):
    name: str
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096
    temperature: float = 0.0
    system_prompt: str = ""
    tools: list[str] = Field(default_factory=list)
    max_iterations: int = 10
    metadata: dict[str, Any] = Field(default_factory=dict)
