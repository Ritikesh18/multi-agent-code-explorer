"""Custom exception hierarchy for the multi-agent system."""


class AgentError(Exception):
    """Base exception for all agent errors."""

    def __init__(self, message: str, agent: str = "unknown", correlation_id: str | None = None):
        super().__init__(message)
        self.agent = agent
        self.correlation_id = correlation_id


class AgentUnavailableError(AgentError):
    """Raised when an agent cannot be reached."""


class AgentTimeoutError(AgentError):
    """Raised when an agent call exceeds the timeout."""


class ToolExecutionError(AgentError):
    """Raised when an MCP tool fails during execution."""

    def __init__(self, message: str, tool: str, agent: str = "unknown", correlation_id: str | None = None):
        super().__init__(message, agent=agent, correlation_id=correlation_id)
        self.tool = tool


class GraphQueryError(AgentError):
    """Raised when a Neo4j query fails."""


class IndexingError(AgentError):
    """Raised when repository indexing fails."""


class LLMError(AgentError):
    """Raised when the LLM API call fails."""


class SessionNotFoundError(Exception):
    """Raised when a conversation session does not exist."""

    def __init__(self, session_id: str):
        super().__init__(f"Session not found: {session_id}")
        self.session_id = session_id


class ValidationError(Exception):
    """Raised when input validation fails at an agent boundary."""
