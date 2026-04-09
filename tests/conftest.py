"""Shared pytest fixtures."""

import pytest


@pytest.fixture(autouse=True)
def _reset_bus():
    """Reset the global message bus between tests."""
    from agentforge.message_bus import bus
    bus.clear()
    yield
    bus.clear()
