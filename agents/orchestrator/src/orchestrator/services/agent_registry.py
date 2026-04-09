"""MCP client connections to sub-agents."""
import json
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import httpx
from mcp import ClientSession
from mcp.client.sse import sse_client
from shared.exceptions import AgentUnavailableError, ToolExecutionError
from shared.logging import get_logger

from orchestrator.config import settings

logger = get_logger(__name__)

AGENT_URLS = {
    "indexer": settings.indexer_url,
    "graph_query": settings.graph_query_url,
    "code_analyst": settings.code_analyst_url,
}


@asynccontextmanager
async def _agent_session(agent_name: str) -> AsyncGenerator[ClientSession, None]:
    """Context manager that yields an MCP ClientSession for a sub-agent."""
    url = AGENT_URLS.get(agent_name)
    if url is None:
        raise AgentUnavailableError(f"Unknown agent: {agent_name}", agent=agent_name)

    sse_url = f"{url}/sse"
    try:
        async with sse_client(sse_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    except Exception as exc:
        raise AgentUnavailableError(
            f"Cannot connect to {agent_name} at {sse_url}: {exc}",
            agent=agent_name,
        ) from exc


async def call_tool(agent_name: str, tool_name: str, arguments: dict[str, Any]) -> Any:
    """Call an MCP tool on a sub-agent and return the result.

    Args:
        agent_name: Name of the sub-agent (indexer, graph_query, code_analyst).
        tool_name: MCP tool name to invoke.
        arguments: Tool arguments.

    Returns:
        Tool result (parsed from JSON if possible).

    Raises:
        AgentUnavailableError: If the agent cannot be reached.
        ToolExecutionError: If the tool call fails.
    """
    logger.info("calling_tool", agent=agent_name, tool=tool_name)
    try:
        async with _agent_session(agent_name) as session:
            result = await session.call_tool(tool_name, arguments)
            # Extract text content from MCP result
            if result.content:
                text = result.content[0].text if hasattr(result.content[0], "text") else str(result.content[0])
                try:
                    return json.loads(text)
                except (json.JSONDecodeError, TypeError):
                    return text
            return {}
    except AgentUnavailableError:
        raise
    except Exception as exc:
        raise ToolExecutionError(
            f"Tool '{tool_name}' failed on {agent_name}: {exc}",
            tool=tool_name,
            agent=agent_name,
        ) from exc


async def check_agent_health(agent_name: str) -> dict:
    """Check if a sub-agent is reachable via its HTTP health endpoint.

    Returns:
        Dict with status and error info.
    """
    url = AGENT_URLS.get(agent_name, "")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{url}/health")
            resp.raise_for_status()
            return {"name": agent_name, "status": "healthy", "url": url}
    except Exception as exc:
        return {"name": agent_name, "status": "unhealthy", "url": url, "error": str(exc)}
