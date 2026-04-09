"""Tests for the tool system."""

import tempfile
from pathlib import Path

import pytest

from agentforge.tools.base import BaseTool, ToolRegistry
from agentforge.tools.builtin import FileReadTool, FileWriteTool


@pytest.mark.asyncio
async def test_file_read_tool():
    tool = FileReadTool()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("hello world")
        f.flush()
        result = await tool(path=f.name)
    assert result.result == "hello world"
    assert result.error is None


@pytest.mark.asyncio
async def test_file_read_not_found():
    tool = FileReadTool()
    result = await tool(path="/nonexistent/file.txt")
    assert result.error is not None
    assert "not found" in result.error.lower()


@pytest.mark.asyncio
async def test_file_write_tool():
    tool = FileWriteTool()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "sub" / "test.txt"
        result = await tool(path=str(path), content="hello")
        assert result.error is None
        assert path.read_text() == "hello"


def test_tool_registry():
    reg = ToolRegistry()
    tool = FileReadTool()
    reg.register(tool)

    assert "file_read" in reg
    assert reg.get("file_read") is tool
    assert "file_read" in reg.list_tools()


def test_tool_schema():
    tool = FileReadTool()
    schema = tool.schema
    assert schema["name"] == "file_read"
    assert "input_schema" in schema
