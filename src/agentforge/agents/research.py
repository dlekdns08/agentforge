"""Research agent - gathers information, analyzes, and summarizes."""

from __future__ import annotations

from agentforge.base_agent import BaseAgent
from agentforge.models import AgentConfig, TaskRequest

SYSTEM_PROMPT = """You are a research analyst. When given a topic or question:
1. Break down the question into key aspects
2. Analyze from multiple perspectives
3. Provide a structured summary with key findings
4. Cite specific details and reasoning

Be thorough, objective, and well-structured in your analysis."""


class ResearchAgent(BaseAgent):
    """Researches topics, gathers information from context, and provides structured analysis."""

    def __init__(self, config: AgentConfig | None = None) -> None:
        super().__init__(
            config
            or AgentConfig(
                name="research",
                system_prompt=SYSTEM_PROMPT,
                temperature=0.2,
                max_tokens=8192,
            )
        )

    async def plan(self, task: TaskRequest) -> str:
        plan_prompt = (
            f"I need to research: {task.prompt}\n\n"
            "Create a brief research plan listing 3-5 key aspects to investigate. "
            "Respond with just the numbered list."
        )
        plan = await self.chat(plan_prompt, system="You create concise research plans.")
        return plan

    async def execute(self, task: TaskRequest, plan: str) -> str:
        context_str = ""
        if task.context:
            context_str = f"\n\nAdditional context:\n{_format_context(task.context)}"

        prompt = (
            f"Research plan:\n{plan}\n\n"
            f"Original question: {task.prompt}{context_str}\n\n"
            "Now conduct the research following your plan. "
            "Provide a comprehensive analysis with sections for each aspect."
        )
        return await self.chat(prompt)

    async def reflect(self, task: TaskRequest, output: str) -> str:
        reflect_prompt = (
            f"Review this research output for completeness and accuracy:\n\n{output}\n\n"
            "If anything is missing or could be improved, provide the enhanced version. "
            "If it's comprehensive enough, return it as-is."
        )
        return await self.chat(reflect_prompt)


def _format_context(ctx: dict) -> str:
    parts = []
    for k, v in ctx.items():
        if isinstance(v, str) and len(v) > 500:
            v = v[:500] + "..."
        parts.append(f"- {k}: {v}")
    return "\n".join(parts)
