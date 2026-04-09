"""Writer agent - generates documentation, content, and structured text."""

from __future__ import annotations

from agentforge.base_agent import BaseAgent
from agentforge.models import AgentConfig, TaskRequest

SYSTEM_PROMPT = """You are a professional technical writer. You produce clear, well-structured content.
Adapt your tone and format to the request: documentation, blog posts, reports, emails, etc.
Use markdown formatting. Be concise but thorough."""


class WriterAgent(BaseAgent):
    """Generates documentation, reports, blog posts, and other structured content."""

    def __init__(self, config: AgentConfig | None = None) -> None:
        super().__init__(
            config
            or AgentConfig(
                name="writer",
                system_prompt=SYSTEM_PROMPT,
                temperature=0.3,
                max_tokens=8192,
            )
        )

    async def plan(self, task: TaskRequest) -> str:
        content_type = task.context.get("type", "document")
        tone = task.context.get("tone", "professional")
        audience = task.context.get("audience", "technical")

        plan_prompt = (
            f"I need to write a {content_type} about: {task.prompt}\n"
            f"Tone: {tone}, Audience: {audience}\n\n"
            "Create a brief outline with sections and key points to cover. "
            "Respond with just the outline."
        )
        return await self.chat(plan_prompt, system="You create content outlines.")

    async def execute(self, task: TaskRequest, plan: str) -> str:
        context_str = ""
        if "source_material" in task.context:
            context_str = f"\n\nSource material:\n{task.context['source_material']}"

        prompt = (
            f"Outline:\n{plan}\n\n"
            f"Original request: {task.prompt}{context_str}\n\n"
            "Now write the complete content following the outline. "
            "Use proper markdown formatting."
        )
        return await self.chat(prompt)

    async def reflect(self, task: TaskRequest, output: str) -> str:
        reflect_prompt = (
            f"Review this content for clarity, structure, and completeness:\n\n"
            f"{output}\n\n"
            "Fix any issues and return the polished version."
        )
        return await self.chat(reflect_prompt)
