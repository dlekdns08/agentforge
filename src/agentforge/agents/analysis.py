"""Analysis agent - data analysis, pattern recognition, and insights."""

from __future__ import annotations

from agentforge.base_agent import BaseAgent
from agentforge.models import AgentConfig, Finding, Severity, TaskRequest

SYSTEM_PROMPT = """You are a data analyst. When given data or information:
1. Identify patterns and trends
2. Highlight anomalies or outliers
3. Provide actionable insights
4. Support conclusions with evidence from the data

Format findings clearly with severity ratings when appropriate.
Use [SEVERITY] Finding title | Description format for key insights."""


class AnalysisAgent(BaseAgent):
    """Analyzes data, identifies patterns, and provides actionable insights."""

    def __init__(self, config: AgentConfig | None = None) -> None:
        super().__init__(
            config
            or AgentConfig(
                name="analysis",
                system_prompt=SYSTEM_PROMPT,
                temperature=0.1,
                max_tokens=8192,
            )
        )

    async def plan(self, task: TaskRequest) -> str:
        data_type = task.context.get("data_type", "general")
        plan_prompt = (
            f"I need to analyze ({data_type}): {task.prompt}\n\n"
            "What are the key dimensions to analyze? "
            "List 3-5 analysis angles as a numbered list."
        )
        return await self.chat(plan_prompt, system="You plan data analysis approaches.")

    async def execute(self, task: TaskRequest, plan: str) -> str:
        data = task.context.get("data", "")
        prompt = (
            f"Analysis plan:\n{plan}\n\n"
            f"Data/Information to analyze:\n{data or task.prompt}\n\n"
            "Conduct the analysis following your plan. "
            "For each key finding, use this format:\n"
            "[SEVERITY] Finding title | Description\n"
            "Where SEVERITY is INFO, LOW, MEDIUM, HIGH, or CRITICAL."
        )
        result = await self.chat(prompt)
        self._parse_findings(result)
        return result

    def _parse_findings(self, text: str) -> None:
        for line in text.split("\n"):
            line = line.strip()
            if not line.startswith("["):
                continue
            try:
                bracket_end = line.index("]")
                severity_str = line[1:bracket_end].strip().lower()
                severity = Severity(severity_str)
                rest = line[bracket_end + 1 :].strip()
                parts = [p.strip() for p in rest.split("|")]
                self.add_finding(
                    category="analysis",
                    title=parts[0] if parts else "Finding",
                    description=parts[1] if len(parts) > 1 else "",
                    severity=severity,
                )
            except (ValueError, IndexError):
                continue
