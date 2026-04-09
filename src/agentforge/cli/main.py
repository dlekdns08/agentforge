"""Rich CLI interface for AgentForge."""

from __future__ import annotations

import asyncio
import uuid

import click
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.theme import Theme

from agentforge.agents import AnalysisAgent, CodeReviewAgent, ResearchAgent, WriterAgent
from agentforge.message_bus import bus
from agentforge.models import TaskRequest
from agentforge.orchestrator import Orchestrator

console = Console(
    theme=Theme(
        {
            "agent": "bold cyan",
            "status": "bold yellow",
            "success": "bold green",
            "error": "bold red",
        }
    )
)


def _create_orchestrator() -> Orchestrator:
    orch = Orchestrator()
    orch.register(CodeReviewAgent())
    orch.register(ResearchAgent())
    orch.register(WriterAgent())
    orch.register(AnalysisAgent())
    return orch


@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """AgentForge - Multi-agent orchestration framework."""


@cli.command()
@click.argument("prompt")
@click.option("--agent", "-a", default=None, help="Target agent name")
@click.option("--context", "-c", multiple=True, help="Context key=value pairs")
def run(prompt: str, agent: str | None, context: tuple[str, ...]) -> None:
    """Run a single task through the orchestrator."""
    ctx_dict = {}
    for item in context:
        if "=" in item:
            k, v = item.split("=", 1)
            ctx_dict[k.strip()] = v.strip()

    task = TaskRequest(prompt=prompt, target_agent=agent, context=ctx_dict)
    orch = _create_orchestrator()

    async def _run() -> None:
        # Subscribe to events for live output
        async def on_status(agent_name: str, status: str, **_):
            console.print(f"  [{agent_name}] {status}", style="status")

        bus.subscribe("agent.status", on_status)

        console.print(Panel(f"Task: {prompt}", title="AgentForge", style="agent"))
        if agent:
            console.print(f"  Target: {agent}", style="status")

        result = await orch.route(task)

        if result.success:
            console.print(Panel(Markdown(result.output), title=f"Result ({result.agent_name})", style="success"))
        else:
            console.print(Panel(result.output, title="Error", style="error"))

        if result.findings:
            table = Table(title="Findings")
            table.add_column("Severity", style="bold")
            table.add_column("Category")
            table.add_column("Title")
            table.add_column("Description")
            for f in result.findings:
                sev_style = {
                    "critical": "bold red",
                    "high": "red",
                    "medium": "yellow",
                    "low": "cyan",
                    "info": "dim",
                }.get(f.severity.value, "")
                table.add_row(f.severity.value.upper(), f.category, f.title, f.description, style=sev_style)
            console.print(table)

        console.print(f"\nCompleted in {result.duration_ms:.0f}ms | Agent: {result.agent_name}")

    asyncio.run(_run())


@cli.command()
@click.option("--agent", "-a", default=None, help="Start with a specific agent")
def chat(agent: str | None) -> None:
    """Interactive chat session with agents."""
    orch = _create_orchestrator()
    session_id = uuid.uuid4().hex[:8]

    console.print(
        Panel(
            "Welcome to AgentForge Chat!\n"
            "Type your message to chat with AI agents.\n"
            "Commands: /agents, /switch <name>, /quit",
            title="AgentForge Chat",
            style="agent",
        )
    )
    console.print(f"Session: {session_id}")
    if agent:
        console.print(f"Agent: {agent}")

    current_agent = agent

    async def _chat_loop() -> None:
        nonlocal current_agent
        while True:
            try:
                user_input = Prompt.ask("\n[bold cyan]You[/]")
            except (EOFError, KeyboardInterrupt):
                console.print("\nGoodbye!", style="agent")
                break

            if not user_input.strip():
                continue

            if user_input.strip() == "/quit":
                console.print("Goodbye!", style="agent")
                break

            if user_input.strip() == "/agents":
                for name, ag in orch.agents.items():
                    marker = " *" if name == current_agent else ""
                    console.print(f"  {name}: {type(ag).__doc__ or 'No description'}{marker}")
                continue

            if user_input.strip().startswith("/switch "):
                name = user_input.strip().split(" ", 1)[1]
                if name in orch.agents:
                    current_agent = name
                    console.print(f"Switched to {name}", style="success")
                else:
                    console.print(f"Unknown agent: {name}", style="error")
                continue

            task = TaskRequest(
                prompt=user_input,
                target_agent=current_agent,
                context={"session_id": session_id},
            )

            with console.status("Thinking...", spinner="dots"):
                result = await orch.route(task)

            if result.success:
                console.print(f"\n[bold green]{result.agent_name}[/]:")
                console.print(Markdown(result.output))
            else:
                console.print(f"\nError: {result.output}", style="error")

    asyncio.run(_chat_loop())


@cli.command()
def agents() -> None:
    """List all available agents."""
    orch = _create_orchestrator()
    table = Table(title="Available Agents")
    table.add_column("Name", style="bold cyan")
    table.add_column("Description")
    table.add_column("Status")

    for name, ag in orch.agents.items():
        table.add_row(name, type(ag).__doc__ or "-", ag.status.value)

    console.print(table)


@cli.command()
@click.argument("file_path")
@click.option("--categories", "-c", default="bugs,security,style,performance")
def review(file_path: str, categories: str) -> None:
    """Review a code file."""
    from pathlib import Path

    path = Path(file_path)
    if not path.exists():
        console.print(f"File not found: {file_path}", style="error")
        return

    code = path.read_text()
    cats = [c.strip() for c in categories.split(",")]

    task = TaskRequest(
        prompt=f"Review this code from {file_path}",
        target_agent="code_review",
        context={"code": code, "categories": cats},
    )

    orch = _create_orchestrator()

    async def _review() -> None:
        console.print(Panel(f"Reviewing: {file_path}", title="Code Review", style="agent"))
        with console.status("Analyzing...", spinner="dots"):
            result = await orch.route(task)
        console.print(Markdown(result.output))

    asyncio.run(_review())


@cli.command()
def serve() -> None:
    """Start the AgentForge API server."""
    import uvicorn

    from agentforge.config import settings

    console.print(
        Panel(
            f"Starting API server on {settings.host}:{settings.port}",
            title="AgentForge Server",
            style="agent",
        )
    )
    uvicorn.run(
        "agentforge.server.app:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )


if __name__ == "__main__":
    cli()
