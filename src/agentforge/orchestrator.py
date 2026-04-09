"""Orchestrator - routes tasks to agents, manages workflows and parallel execution."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import anthropic

from agentforge.base_agent import BaseAgent
from agentforge.config import settings
from agentforge.message_bus import bus
from agentforge.models import AgentConfig, AgentStatus, TaskRequest, TaskResult


class Orchestrator:
    """Central coordinator that routes tasks to specialized agents."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}
        self._semaphore = asyncio.Semaphore(settings.max_concurrent_agents)
        self._client: anthropic.AsyncAnthropic | None = None

    @property
    def client(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            self._client = anthropic.AsyncAnthropic(
                api_key=settings.anthropic_api_key or None
            )
        return self._client

    def register(self, agent: BaseAgent) -> None:
        self._agents[agent.name] = agent
        bus.subscribe("agent.status", self._on_agent_status)

    def unregister(self, name: str) -> None:
        self._agents.pop(name, None)

    def get_agent(self, name: str) -> BaseAgent | None:
        return self._agents.get(name)

    @property
    def agents(self) -> dict[str, BaseAgent]:
        return dict(self._agents)

    async def route(self, task: TaskRequest) -> TaskResult:
        """Route a task to the appropriate agent, or auto-select using Claude."""
        start = time.perf_counter()

        if task.target_agent and task.target_agent in self._agents:
            agent = self._agents[task.target_agent]
        else:
            agent = await self._auto_select(task)

        await bus.publish("orchestrator.routed", agent_name=agent.name, task_id=task.id)

        async with self._semaphore:
            result = await agent.run(task)

        result.duration_ms = (time.perf_counter() - start) * 1000
        await bus.publish(
            "orchestrator.completed",
            agent_name=agent.name,
            task_id=task.id,
            status=result.status.value,
        )
        return result

    async def run_parallel(self, tasks: list[TaskRequest]) -> list[TaskResult]:
        """Run multiple tasks in parallel across agents."""
        coros = [self.route(task) for task in tasks]
        return await asyncio.gather(*coros)

    async def run_pipeline(self, tasks: list[TaskRequest]) -> list[TaskResult]:
        """Run tasks sequentially, passing each result as context to the next."""
        results: list[TaskResult] = []
        for task in tasks:
            if results:
                task.context["previous_result"] = results[-1].output
            result = await self.route(task)
            results.append(result)
            if not result.success:
                break
        return results

    async def _auto_select(self, task: TaskRequest) -> BaseAgent:
        """Use Claude to pick the best agent for a task."""
        if len(self._agents) == 1:
            return next(iter(self._agents.values()))

        agent_descriptions = "\n".join(
            f"- {name}: {type(agent).__doc__ or 'No description'}"
            for name, agent in self._agents.items()
        )

        try:
            response = await self.client.messages.create(
                model=settings.default_model,
                max_tokens=50,
                temperature=0.0,
                system="You are a task router. Given agent descriptions and a task, respond with ONLY the agent name that best fits.",
                messages=[
                    {
                        "role": "user",
                        "content": f"Agents:\n{agent_descriptions}\n\nTask: {task.prompt}\n\nBest agent name:",
                    }
                ],
            )
            chosen = response.content[0].text.strip().lower()
            for name in self._agents:
                if name.lower() in chosen or chosen in name.lower():
                    return self._agents[name]
        except Exception:
            pass

        # Fallback: first agent
        return next(iter(self._agents.values()))

    async def _on_agent_status(self, agent_name: str, status: str, **_: Any) -> None:
        await bus.publish("orchestrator.agent_update", agent_name=agent_name, status=status)

    def status(self) -> dict[str, str]:
        return {name: agent.status.value for name, agent in self._agents.items()}
