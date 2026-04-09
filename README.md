# AgentForge

Multi-agent orchestration framework powered by Claude.

## Architecture

```
┌─────────────────────────────────────────────────┐
│                  Orchestrator                    │
│  ┌──────────┐ ┌──────────┐ ┌──────────────────┐ │
│  │  Router   │ │ Pipeline │ │ Parallel Runner  │ │
│  └──────────┘ └──────────┘ └──────────────────┘ │
├─────────────────────────────────────────────────┤
│                 Message Bus                      │
├─────────────────────────────────────────────────┤
│              Specialized Agents                  │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌──────────┐ │
│  │ Code   │ │Research│ │ Writer │ │ Analysis │ │
│  │ Review │ │        │ │        │ │          │ │
│  └────────┘ └────────┘ └────────┘ └──────────┘ │
├─────────────────────────────────────────────────┤
│  Tools          │  Memory (SQLite)   │  Config  │
│  - File R/W     │  - Conversations   │          │
│  - Shell        │  - Agent Memory    │          │
│  - Web Fetch    │  - Search          │          │
└─────────────────────────────────────────────────┘
```

## Quick Start

```bash
# Install
cd agentforge
uv sync

# Set API key
export ANTHROPIC_API_KEY=sk-ant-xxxxx

# CLI
uv run agentforge agents          # List agents
uv run agentforge run "explain async/await in Python" --agent research
uv run agentforge review main.py  # Code review
uv run agentforge chat            # Interactive chat

# API Server
uv run agentforge serve           # http://localhost:8000
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/agents` | List agents |
| POST | `/tasks` | Run single task |
| POST | `/tasks/parallel` | Run tasks in parallel |
| POST | `/tasks/pipeline` | Run sequential pipeline |
| POST | `/memory` | Store memory |
| POST | `/memory/search` | Search memory |
| WS | `/ws` | WebSocket for real-time |

## Agent Lifecycle

Each agent follows: **Plan -> Execute -> Reflect**

1. **Plan**: Analyze the task and create a strategy
2. **Execute**: Perform the work using Claude + tools
3. **Reflect**: Review and improve the output

## Creating Custom Agents

```python
from agentforge.base_agent import BaseAgent
from agentforge.models import AgentConfig, TaskRequest

class MyAgent(BaseAgent):
    """My custom agent description."""

    def __init__(self):
        super().__init__(AgentConfig(
            name="my_agent",
            system_prompt="You are a helpful assistant.",
            temperature=0.2,
        ))

    async def execute(self, task: TaskRequest, plan: str) -> str:
        return await self.chat(task.prompt)
```

## Tests

```bash
uv run pytest tests/ -v
```
