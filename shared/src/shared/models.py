"""Shared Pydantic models used across all services."""
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Chat / Conversation models
# ---------------------------------------------------------------------------


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10_000)
    session_id: str | None = Field(default=None, description="Omit to start a new session")


class ChatResponse(BaseModel):
    session_id: str
    message: str
    agent_trace: list[str] = Field(default_factory=list, description="Agents involved in answer")
    correlation_id: str | None = None


# ---------------------------------------------------------------------------
# Orchestration models
# ---------------------------------------------------------------------------


class QueryIntent(str, Enum):
    SIMPLE_LOOKUP = "simple_lookup"
    RELATIONSHIP_QUERY = "relationship_query"
    CODE_ANALYSIS = "code_analysis"
    COMPLEX_SYNTHESIS = "complex_synthesis"


class AgentCall(BaseModel):
    agent: str
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class OrchestrateRequest(BaseModel):
    message: str
    session_id: str
    history: list[ChatMessage] = Field(default_factory=list)
    correlation_id: str | None = None


class OrchestrateResponse(BaseModel):
    answer: str
    session_id: str
    agents_called: list[str] = Field(default_factory=list)
    correlation_id: str | None = None


# ---------------------------------------------------------------------------
# Indexing models
# ---------------------------------------------------------------------------


class IndexJobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class IndexJob(BaseModel):
    job_id: str
    status: IndexJobStatus = IndexJobStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    error: str | None = None
    stats: dict[str, int] = Field(default_factory=dict)


class IndexRequest(BaseModel):
    repo_url: str = Field(default="https://github.com/tiangolo/fastapi")
    incremental: bool = Field(default=False)


# ---------------------------------------------------------------------------
# Knowledge graph entity models
# ---------------------------------------------------------------------------


class CodeEntityType(str, Enum):
    MODULE = "Module"
    CLASS = "Class"
    FUNCTION = "Function"
    METHOD = "Method"
    PARAMETER = "Parameter"
    DECORATOR = "Decorator"
    IMPORT = "Import"


class CodeEntity(BaseModel):
    name: str
    entity_type: CodeEntityType
    file_path: str
    line_number: int | None = None
    docstring: str | None = None
    signature: str | None = None
    is_async: bool = False


class GraphStats(BaseModel):
    node_counts: dict[str, int] = Field(default_factory=dict)
    relationship_counts: dict[str, int] = Field(default_factory=dict)
    total_files_indexed: int = 0


# ---------------------------------------------------------------------------
# Health models
# ---------------------------------------------------------------------------


class AgentHealth(BaseModel):
    name: str
    status: str  # "healthy" | "unhealthy" | "unknown"
    url: str
    error: str | None = None


class SystemHealth(BaseModel):
    overall: str
    agents: list[AgentHealth]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
