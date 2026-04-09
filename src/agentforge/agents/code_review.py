"""Code review agent - analyzes code for bugs, security, style, and performance."""

from __future__ import annotations

import asyncio

from agentforge.base_agent import BaseAgent
from agentforge.models import AgentConfig, Finding, Severity, TaskRequest

REVIEW_CATEGORIES = ["bugs", "security", "style", "performance"]

SYSTEM_PROMPT = """You are an expert code reviewer. Analyze the provided code and identify issues.
For each issue found, respond in this exact format (one per line):

[SEVERITY:category] title | description | suggestion

Where SEVERITY is one of: INFO, LOW, MEDIUM, HIGH, CRITICAL
And category is one of: bugs, security, style, performance

Be thorough but practical. Only flag real issues, not style preferences."""


class CodeReviewAgent(BaseAgent):
    """Reviews code diffs for bugs, security vulnerabilities, style issues, and performance problems."""

    def __init__(self, config: AgentConfig | None = None) -> None:
        super().__init__(
            config
            or AgentConfig(
                name="code_review",
                system_prompt=SYSTEM_PROMPT,
                temperature=0.0,
            )
        )

    async def plan(self, task: TaskRequest) -> str:
        code = task.context.get("code", task.prompt)
        categories = task.context.get("categories", REVIEW_CATEGORIES)
        return f"Review code across categories: {', '.join(categories)}\n\nCode:\n{code}"

    async def execute(self, task: TaskRequest, plan: str) -> str:
        categories = task.context.get("categories", REVIEW_CATEGORIES)

        # Run parallel reviews for each category
        reviews = await asyncio.gather(
            *[self._review_category(plan, cat) for cat in categories]
        )

        all_findings: list[str] = []
        for cat, review_text in zip(categories, reviews):
            self._parse_findings(review_text, cat)
            all_findings.append(f"## {cat.title()}\n{review_text}")

        return "\n\n".join(all_findings)

    async def _review_category(self, plan: str, category: str) -> str:
        prompt = f"Focus specifically on {category} issues:\n\n{plan}"
        return await self.chat(prompt, system=SYSTEM_PROMPT)

    def _parse_findings(self, text: str, default_category: str) -> None:
        for line in text.split("\n"):
            line = line.strip()
            if not line.startswith("["):
                continue
            try:
                bracket_end = line.index("]")
                header = line[1:bracket_end]
                rest = line[bracket_end + 1 :].strip()

                severity_str, _, category = header.partition(":")
                severity = Severity(severity_str.strip().lower())
                category = category.strip() or default_category

                parts = [p.strip() for p in rest.split("|")]
                title = parts[0] if parts else "Issue found"
                description = parts[1] if len(parts) > 1 else ""
                suggestion = parts[2] if len(parts) > 2 else None

                self.add_finding(
                    category=category,
                    title=title,
                    description=description,
                    severity=severity,
                    suggestion=suggestion,
                )
            except (ValueError, IndexError):
                continue

    async def reflect(self, task: TaskRequest, output: str) -> str:
        if not self.findings:
            return output + "\n\nNo issues found. Code looks good!"

        summary = f"\n\n---\nSummary: {len(self.findings)} issues found"
        by_severity = {}
        for f in self.findings:
            by_severity.setdefault(f.severity.value, 0)
            by_severity[f.severity.value] += 1
        for sev, count in sorted(by_severity.items()):
            summary += f"\n  {sev}: {count}"
        return output + summary
