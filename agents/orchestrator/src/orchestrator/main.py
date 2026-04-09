"""Orchestrator Agent — MCP server + HTTP API for the Gateway."""
import asyncio
import json
import uuid
from contextlib import asynccontextmanager

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from shared.logging import bind_correlation_id, configure_logging, get_logger
from shared.models import MessageRole, OrchestrateRequest, OrchestrateResponse
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from orchestrator.config import settings
from orchestrator.services.agent_registry import call_tool, check_agent_health
from orchestrator.services.groq_client import classify_query, synthesize
from orchestrator.services.memory import (
    append_message,
    delete_session,
    get_history,
    start_cleanup,
    stop_cleanup,
)

configure_logging("orchestrator", settings.log_level)
logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# MCP server — required orchestrator tools exposed via SSE
# ---------------------------------------------------------------------------

mcp = FastMCP("orchestrator-agent")


@mcp.tool()
async def analyze_query(query: str, session_id: str = "") -> dict:
    """Classify query intent and extract key entities.

    Args:
        query: The user's natural language question.
        session_id: Optional session ID for conversation context.

    Returns:
        Dict with intent, agents_needed, entities, and reasoning.
    """
    history = get_history(session_id) if session_id else []
    return await classify_query(query, history)


@mcp.tool()
async def route_to_agents(query: str, session_id: str = "") -> dict:
    """Determine which agents and tools should handle the query.

    Args:
        query: The user's natural language question.
        session_id: Optional session ID for conversation context.

    Returns:
        Dict with agents_needed, tool selections, entities, and reasoning.
    """
    history = get_history(session_id) if session_id else []
    classification = await classify_query(query, history)
    return {
        "agents_needed": classification.get("agents_needed", []),
        "graph_query_tools": classification.get("graph_query_tools", []),
        "code_analyst_tools": classification.get("code_analyst_tools", []),
        "entities": classification.get("entities", []),
        "reasoning": classification.get("reasoning", ""),
    }


@mcp.tool()
async def get_conversation_context(session_id: str) -> dict:
    """Retrieve conversation history for a session.

    Args:
        session_id: The session identifier.

    Returns:
        Dict with session_id, messages list, and message_count.
    """
    history = get_history(session_id)
    return {
        "session_id": session_id,
        "messages": [
            {"role": msg.role.value, "content": msg.content}
            for msg in history
        ],
        "message_count": len(history),
    }


@mcp.tool()
async def synthesize_response(
    query: str,
    agent_results: str,
    session_id: str = "",
) -> str:
    """Combine agent outputs into a coherent final answer.

    Args:
        query: The original user question.
        agent_results: JSON-encoded dict mapping agent_name to result text.
        session_id: Optional session ID for conversation context.

    Returns:
        Synthesized natural language answer.
    """
    history = get_history(session_id) if session_id else []
    try:
        results_dict = json.loads(agent_results) if isinstance(agent_results, str) else agent_results
    except (json.JSONDecodeError, TypeError):
        results_dict = {"result": str(agent_results)}
    return await synthesize(query, results_dict, history)


# ---------------------------------------------------------------------------
# Core orchestration logic (shared by HTTP API and MCP tools)
# ---------------------------------------------------------------------------


async def _orchestrate(req: OrchestrateRequest) -> OrchestrateResponse:
    """Classify → call agents → synthesize → update memory."""
    cid = bind_correlation_id(req.correlation_id)
    history = get_history(req.session_id)

    # 1. Classify query
    classification = await classify_query(req.message, history)
    logger.info(
        "query_classified",
        intent=classification.get("intent"),
        agents=classification.get("agents_needed"),
        correlation_id=cid,
    )

    agents_called: list[str] = []
    agent_results: dict[str, str] = {}

    agents_needed = classification.get("agents_needed", ["graph_query", "code_analyst"])
    entities = classification.get("entities", [])
    graph_tools = classification.get("graph_query_tools", ["find_entity"])

    tasks = []
    if "graph_query" in agents_needed:
        agents_called.append("graph_query")
        entity_name = entities[0] if entities else req.message.split()[-1]
        tasks.append(("graph_query", "find_entity", {"name": entity_name}))
        if "get_dependencies" in graph_tools and entities:
            tasks.append(("graph_query", "get_dependencies", {"name": entity_name}))

    # Run graph tasks
    graph_result_parts = []
    for agent, tool, args in tasks:
        try:
            result = await asyncio.wait_for(
                call_tool(agent, tool, args),
                timeout=settings.agent_timeout_seconds,
            )
            graph_result_parts.append(f"**{tool}**: {result}")
        except Exception as exc:
            logger.warning("agent_tool_failed", agent=agent, tool=tool, error=str(exc))
            graph_result_parts.append(f"**{tool}**: (unavailable: {exc})")

    if graph_result_parts:
        agent_results["graph_query"] = "\n".join(graph_result_parts)

    # Code analyst — resolve file path from graph, then explain
    if "code_analyst" in agents_needed and entities:
        agents_called.append("code_analyst")
        entity = entities[0]
        analyst_parts = []
        try:
            graph_entity = await asyncio.wait_for(
                call_tool("graph_query", "find_entity", {"name": entity, "limit": 1}),
                timeout=settings.agent_timeout_seconds,
            )
            file_path = None
            if isinstance(graph_entity, dict) and graph_entity.get("entities"):
                file_path = graph_entity["entities"][0].get("file_path")

            if file_path:
                result = await asyncio.wait_for(
                    call_tool("code_analyst", "explain_implementation", {
                        "entity_name": entity,
                        "file_path": file_path,
                        "entity_type": "function",
                    }),
                    timeout=settings.agent_timeout_seconds,
                )
                analyst_parts.append(f"**explain_implementation**: {result}")
            else:
                analyst_parts.append(f"(Could not resolve file path for '{entity}')")
        except Exception as exc:
            logger.warning("code_analyst_failed", error=str(exc))
            analyst_parts.append(f"(Code analyst unavailable: {exc})")

        if analyst_parts:
            agent_results["code_analyst"] = "\n".join(analyst_parts)

    # 3. Synthesize final answer
    answer = await synthesize(req.message, agent_results, history)

    # 4. Update session memory
    append_message(req.session_id, MessageRole.USER, req.message)
    append_message(req.session_id, MessageRole.ASSISTANT, answer)

    return OrchestrateResponse(
        answer=answer,
        session_id=req.session_id,
        agents_called=list(set(agents_called)),
        correlation_id=cid,
    )


# ---------------------------------------------------------------------------
# Starlette HTTP route handlers (called by the Gateway via plain HTTP)
# ---------------------------------------------------------------------------


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "healthy", "agent": "orchestrator"})


async def orchestrate_handler(request: Request) -> JSONResponse:
    """Main orchestration endpoint called by the Gateway."""
    body = await request.json()
    if not body.get("session_id"):
        body["session_id"] = str(uuid.uuid4())
    try:
        req = OrchestrateRequest(**body)
        result = await _orchestrate(req)
        return JSONResponse(result.model_dump(mode="json"))
    except Exception as exc:
        logger.error("orchestration_failed", error=str(exc))
        return JSONResponse({"detail": str(exc)}, status_code=500)


async def session_handler(request: Request) -> JSONResponse:
    """GET or DELETE /sessions/{session_id}."""
    session_id = request.path_params["session_id"]
    if request.method == "DELETE":
        deleted = delete_session(session_id)
        return JSONResponse({"deleted": deleted, "session_id": session_id})
    history = get_history(session_id)
    return JSONResponse({
        "session_id": session_id,
        "messages": [msg.model_dump(mode="json") for msg in history],
    })


async def agents_health_handler(request: Request) -> JSONResponse:
    """Check health of all sub-agents."""
    results = await asyncio.gather(
        check_agent_health("indexer"),
        check_agent_health("graph_query"),
        check_agent_health("code_analyst"),
    )
    overall = "healthy" if all(r["status"] == "healthy" for r in results) else "degraded"
    return JSONResponse({"overall": overall, "agents": list(results)})


# ---------------------------------------------------------------------------
# MCP SSE transport — makes this a proper MCP server
# ---------------------------------------------------------------------------

sse_transport = SseServerTransport("/messages/")


async def handle_sse(request: Request) -> None:
    async with sse_transport.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await mcp._mcp_server.run(
            streams[0],
            streams[1],
            mcp._mcp_server.create_initialization_options(),
        )


# ---------------------------------------------------------------------------
# Starlette app — dual-mode: MCP server (/sse) + HTTP API (/orchestrate)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: Starlette):
    logger.info("orchestrator_starting", port=settings.orchestrator_port)
    start_cleanup()
    yield
    stop_cleanup()
    logger.info("orchestrator_stopped")


app = Starlette(
    routes=[
        # HTTP API (used by Gateway)
        Route("/health", health),
        Route("/orchestrate", orchestrate_handler, methods=["POST"]),
        Route("/sessions/{session_id}", session_handler, methods=["GET", "DELETE"]),
        Route("/agents/health", agents_health_handler),
        # MCP SSE transport (makes this a proper MCP server)
        Route("/sse", handle_sse),
        Mount("/messages/", app=sse_transport.handle_post_message),
    ],
    lifespan=lifespan,
)


if __name__ == "__main__":
    uvicorn.run(
        "orchestrator.main:app",
        host=settings.orchestrator_host,
        port=settings.orchestrator_port,
        reload=False,
    )
