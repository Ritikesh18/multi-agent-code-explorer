"""Orchestrator Agent configuration."""
from pydantic import Field
from shared.config import LLMSettings


class OrchestratorSettings(LLMSettings):
    orchestrator_port: int = Field(default=8000)
    orchestrator_host: str = Field(default="0.0.0.0")

    # Sub-agent URLs
    indexer_url: str = Field(default="http://indexer:8001")
    graph_query_url: str = Field(default="http://graph_query:8002")
    code_analyst_url: str = Field(default="http://code_analyst:8003")

    # Session memory
    session_ttl_seconds: int = Field(default=3600)
    max_history_messages: int = Field(default=20)

    # Agent timeouts
    agent_timeout_seconds: int = Field(default=60)


settings = OrchestratorSettings()
