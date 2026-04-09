"""Base agent with lifecycle: init -> plan -> execute -> reflect."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any

import anthropic

from agentforge.config import settings
from agentforge.message_bus import bus
from agentforge.models import (
    AgentConfig,
    AgentStatus,
    Finding,
    Message,
    Role,
    TaskRequest,
    TaskResult,
    ToolCall,
)


class BaseAgent(ABC):
    """Abstract base agent with lifecycle management and Claude integration."""

    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.name = config.name
        self.status = AgentStatus.IDLE
        self.messages: list[Message] = []
        self.findings: list[Finding] = []
        self.tool_calls: list[ToolCall] = []
        self._client: anthropic.AsyncAnthropic | None = None
        self._semaphore = asyncio.Semaphore(1)

    @property
    def client(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            self._client = anthropic.AsyncAnthropic(
                api_key=settings.anthropic_api_key or None
            )
        return self._client

    async def run(self, task: TaskRequest) -> TaskResult:
        """Execute the full agent lifecycle."""
        start = time.perf_counter()
        async with self._semaphore:
            try:
                await self._set_status(AgentStatus.PLANNING)
                plan = await self.plan(task)

                await self._set_status(AgentStatus.EXECUTING)
                output = await self.execute(task, plan)

                await self._set_status(AgentStatus.REFLECTING)
                output = await self.reflect(task, output)

                await self._set_status(AgentStatus.DONE)
                return TaskResult(
                    task_id=task.id,
                    agent_name=self.name,
                    status=AgentStatus.DONE,
                    output=output,
                    findings=self.findings.copy(),
                    tool_calls=self.tool_calls.copy(),
                    duration_ms=(time.perf_counter() - start) * 1000,
                )
            except Exception as e:
                await self._set_status(AgentStatus.ERROR)
                return TaskResult(
                    task_id=task.id,
                    agent_name=self.name,
                    status=AgentStatus.ERROR,
                    output=f"Error: {e}",
                    duration_ms=(time.perf_counter() - start) * 1000,
                )

    async def plan(self, task: TaskRequest) -> str:
        """Plan phase - analyze the task and create an execution strategy."""
        return task.prompt

    @abstractmethod
    async def execute(self, task: TaskRequest, plan: str) -> str:
        """Execute phase - perform the actual work. Must be implemented."""
        ...

    async def reflect(self, task: TaskRequest, output: str) -> str:
        """Reflect phase - review and improve the output."""
        return output

    async def chat(self, user_message: str, system: str | None = None) -> str:
        """Send a message to Claude and get a response."""
        self.messages.append(Message(role=Role.USER, content=user_message))

        api_messages = [
            {"role": m.role.value, "content": m.content}
            for m in self.messages
            if m.role in (Role.USER, Role.ASSISTANT)
        ]

        response = await self.client.messages.create(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            system=system or self.config.system_prompt,
            messages=api_messages,
        )

        content = response.content[0].text
        self.messages.append(Message(role=Role.ASSISTANT, content=content))
        return content

    def add_finding(self, **kwargs: Any) -> None:
        kwargs.setdefault("agent_name", self.name)
        self.findings.append(Finding(**kwargs))

    async def _set_status(self, status: AgentStatus) -> None:
        self.status = status
        await bus.publish(
            "agent.status",
            agent_name=self.name,
            status=status.value,
        )

    def reset(self) -> None:
        self.messages.clear()
        self.findings.clear()
        self.tool_calls.clear()
        self.status = AgentStatus.IDLE
