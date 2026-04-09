"""Built-in tools: file operations, shell, web fetch."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import aiofiles
import httpx

from agentforge.tools.base import BaseTool


class FileReadTool(BaseTool):
    name = "file_read"
    description = "Read the contents of a file at the given path."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative file path"},
            },
            "required": ["path"],
        }

    async def run(self, *, path: str) -> str:
        p = Path(path).expanduser()
        if not p.exists():
            raise FileNotFoundError(f"File not found: {path}")
        async with aiofiles.open(p, "r") as f:
            content = await f.read()
        # Truncate very large files
        if len(content) > 50_000:
            return content[:50_000] + f"\n\n... (truncated, total {len(content)} chars)"
        return content


class FileWriteTool(BaseTool):
    name = "file_write"
    description = "Write content to a file, creating directories as needed."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to write to"},
                "content": {"type": "string", "description": "Content to write"},
            },
            "required": ["path", "content"],
        }

    async def run(self, *, path: str, content: str) -> str:
        p = Path(path).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(p, "w") as f:
            await f.write(content)
        return f"Written {len(content)} chars to {path}"


class ShellTool(BaseTool):
    name = "shell"
    description = "Execute a shell command and return stdout/stderr."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute"},
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 30)",
                    "default": 30,
                },
            },
            "required": ["command"],
        }

    async def run(self, *, command: str, timeout: int = 30) -> str:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            return f"Command timed out after {timeout}s"

        output = stdout.decode(errors="replace")
        if stderr:
            output += f"\nSTDERR:\n{stderr.decode(errors='replace')}"
        if proc.returncode != 0:
            output += f"\n(exit code: {proc.returncode})"
        return output[:20_000]


class WebFetchTool(BaseTool):
    name = "web_fetch"
    description = "Fetch content from a URL via HTTP GET."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "URL to fetch"},
            },
            "required": ["url"],
        }

    async def run(self, *, url: str) -> str:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            text = resp.text
        if len(text) > 30_000:
            return text[:30_000] + f"\n\n... (truncated, total {len(text)} chars)"
        return text
