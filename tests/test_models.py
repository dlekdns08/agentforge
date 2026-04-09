"""Tests for core data models."""

from agentforge.models import (
    AgentConfig,
    AgentStatus,
    Finding,
    Message,
    Role,
    Severity,
    TaskRequest,
    TaskResult,
)


def test_message_creation():
    msg = Message(role=Role.USER, content="hello")
    assert msg.role == Role.USER
    assert msg.content == "hello"
    assert msg.id


def test_finding_defaults():
    f = Finding(agent_name="test", category="bugs", title="Bug", description="desc")
    assert f.severity == Severity.INFO
    assert f.agent_name == "test"


def test_task_request():
    task = TaskRequest(prompt="analyze this")
    assert task.prompt == "analyze this"
    assert task.id


def test_task_result_success():
    result = TaskResult(task_id="123", agent_name="test", status=AgentStatus.DONE, output="ok")
    assert result.success is True


def test_task_result_error():
    result = TaskResult(task_id="123", agent_name="test", status=AgentStatus.ERROR, output="fail")
    assert result.success is False


def test_agent_config_defaults():
    config = AgentConfig(name="test")
    assert config.max_tokens == 4096
    assert config.temperature == 0.0
