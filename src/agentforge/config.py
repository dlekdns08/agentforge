"""Application configuration using pydantic-settings."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_prefix": "AGENTFORGE_", "env_file": ".env"}

    anthropic_api_key: str = ""
    default_model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096
    temperature: float = 0.0

    log_level: str = "INFO"
    memory_dir: Path = Path(".agentforge/memory")
    db_path: Path = Path(".agentforge/agentforge.db")

    host: str = "0.0.0.0"
    port: int = 8000

    max_concurrent_agents: int = 5
    max_iterations: int = 10


settings = Settings()
