"""FastAPI server exposing AgentForge capabilities via REST API + WebSocket."""

from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agentforge.agents import AnalysisAgent, CodeReviewAgent, ResearchAgent, WriterAgent
from agentforge.memory import MemoryStore
from agentforge.message_bus import bus
from agentforge.models import TaskRequest
from agentforge.orchestrator import Orchestrator

# --- State ---
orchestrator = Orchestrator()
memory = MemoryStore()
ws_connections: set[WebSocket] = set()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: register agents and event handlers
    orchestrator.register(CodeReviewAgent())
    orchestrator.register(ResearchAgent())
    orchestrator.register(WriterAgent())
    orchestrator.register(AnalysisAgent())

    bus.subscribe("agent.status", _broadcast_event)
    bus.subscribe("orchestrator.routed", _broadcast_event)
    bus.subscribe("orchestrator.completed", _broadcast_event)

    yield

    # Shutdown
    for ws in ws_connections.copy():
        await ws.close()


app = FastAPI(
    title="AgentForge API",
    version="0.1.0",
    description="Multi-agent orchestration framework powered by Claude",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request/Response Models ---

class TaskInput(BaseModel):
    prompt: str
    target_agent: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class PipelineInput(BaseModel):
    tasks: list[TaskInput]


class MemoryInput(BaseModel):
    agent_name: str
    content: str
    category: str = "general"
    metadata: dict[str, Any] = Field(default_factory=dict)


class MemorySearch(BaseModel):
    query: str
    agent_name: str | None = None
    category: str | None = None
    limit: int = 10


# --- Routes ---

@app.get("/health")
async def health():
    return {"status": "ok", "agents": list(orchestrator.agents.keys())}


@app.get("/agents")
async def list_agents():
    return {
        name: {
            "status": agent.status.value,
            "description": type(agent).__doc__ or "",
            "config": {
                "model": agent.config.model,
                "temperature": agent.config.temperature,
                "max_tokens": agent.config.max_tokens,
            },
        }
        for name, agent in orchestrator.agents.items()
    }


@app.post("/tasks")
async def create_task(input: TaskInput):
    task = TaskRequest(
        prompt=input.prompt,
        target_agent=input.target_agent,
        context=input.context,
    )
    result = await orchestrator.route(task)
    return {
        "task_id": result.task_id,
        "agent_name": result.agent_name,
        "status": result.status.value,
        "output": result.output,
        "findings": [f.model_dump() for f in result.findings],
        "duration_ms": result.duration_ms,
    }


@app.post("/tasks/parallel")
async def create_parallel_tasks(input: PipelineInput):
    tasks = [
        TaskRequest(prompt=t.prompt, target_agent=t.target_agent, context=t.context)
        for t in input.tasks
    ]
    results = await orchestrator.run_parallel(tasks)
    return [
        {
            "task_id": r.task_id,
            "agent_name": r.agent_name,
            "status": r.status.value,
            "output": r.output,
            "findings": [f.model_dump() for f in r.findings],
            "duration_ms": r.duration_ms,
        }
        for r in results
    ]


@app.post("/tasks/pipeline")
async def create_pipeline(input: PipelineInput):
    tasks = [
        TaskRequest(prompt=t.prompt, target_agent=t.target_agent, context=t.context)
        for t in input.tasks
    ]
    results = await orchestrator.run_pipeline(tasks)
    return [
        {
            "task_id": r.task_id,
            "agent_name": r.agent_name,
            "status": r.status.value,
            "output": r.output,
            "duration_ms": r.duration_ms,
        }
        for r in results
    ]


@app.post("/memory")
async def store_memory(input: MemoryInput):
    mem_id = await memory.store(
        agent_name=input.agent_name,
        content=input.content,
        category=input.category,
        metadata=input.metadata,
    )
    return {"id": mem_id, "status": "stored"}


@app.post("/memory/search")
async def search_memory(input: MemorySearch):
    results = await memory.search(
        query=input.query,
        agent_name=input.agent_name,
        category=input.category,
        limit=input.limit,
    )
    return {"results": results, "count": len(results)}


@app.get("/status")
async def system_status():
    return {
        "agents": orchestrator.status(),
        "event_count": len(bus.history),
    }


# --- WebSocket ---

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    ws_connections.add(ws)
    try:
        while True:
            data = await ws.receive_text()
            try:
                payload = json.loads(data)
                task = TaskRequest(
                    prompt=payload.get("prompt", ""),
                    target_agent=payload.get("agent"),
                    context=payload.get("context", {}),
                )
                result = await orchestrator.route(task)
                await ws.send_json({
                    "type": "result",
                    "task_id": result.task_id,
                    "agent_name": result.agent_name,
                    "status": result.status.value,
                    "output": result.output,
                })
            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "message": "Invalid JSON"})
    except WebSocketDisconnect:
        ws_connections.discard(ws)


async def _broadcast_event(**data: Any) -> None:
    if not ws_connections:
        return
    message = json.dumps({"type": "event", **{k: str(v) for k, v in data.items()}})
    dead = set()
    for ws in ws_connections:
        try:
            await ws.send_text(message)
        except Exception:
            dead.add(ws)
    ws_connections -= dead
