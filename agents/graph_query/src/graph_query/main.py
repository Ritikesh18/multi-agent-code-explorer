"""Graph Query Agent — MCP server with SSE transport + health endpoint."""
from contextlib import asynccontextmanager

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from shared.exceptions import GraphQueryError
from shared.logging import configure_logging, get_logger
from shared.neo4j_client import close_driver, init_driver, run_query
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from graph_query.config import settings
from graph_query.services.cypher_builder import (
    FIND_ENTITY_BY_NAME,
    FIND_RELATED,
    FIND_SUBCLASSES,
    GET_CLASSES_WITH_DECORATOR,
    GET_DEPENDENCIES,
    GET_DEPENDENTS,
    GET_FUNCTIONS_WITH_DECORATOR,
    GRAPH_STATISTICS,
    RELATIONSHIP_STATISTICS,
    TRACE_IMPORTS,
)

configure_logging("graph_query", settings.log_level)
logger = get_logger(__name__)

mcp = FastMCP("graph-query-agent")

_MAX = settings.max_query_results


@mcp.tool()
async def find_entity(name: str, limit: int = 20) -> dict:
    """Find classes, functions, methods, or modules by name (case-insensitive partial match)."""
    results = await run_query(FIND_ENTITY_BY_NAME, {"name": name, "limit": min(limit, _MAX)})
    return {"entities": results, "count": len(results)}


@mcp.tool()
async def get_dependencies(name: str) -> dict:
    """Find what a class or function depends on (imports, parent classes)."""
    results = await run_query(GET_DEPENDENCIES, {"name": name})
    if not results:
        return {"error": f"Entity '{name}' not found in graph"}
    return results[0]


@mcp.tool()
async def get_dependents(name: str, limit: int = 20) -> dict:
    """Find what depends on a given class or function."""
    results = await run_query(GET_DEPENDENTS, {"name": name, "limit": min(limit, _MAX)})
    if not results:
        return {"error": f"Entity '{name}' not found in graph"}
    return results[0]


@mcp.tool()
async def trace_imports(module_name: str) -> dict:
    """Trace all imports for a given module."""
    results = await run_query(TRACE_IMPORTS, {"module_name": module_name})
    if not results:
        return {"error": f"Module '{module_name}' not found in graph"}
    return results[0]


@mcp.tool()
async def find_related(name: str, relationship_type: str = "CONTAINS", limit: int = 20) -> dict:
    """Find entities related by a specific relationship type."""
    allowed = {"CONTAINS", "IMPORTS", "INHERITS_FROM", "CALLS", "DECORATED_BY", "HAS_PARAMETER", "DEPENDS_ON"}
    if relationship_type not in allowed:
        return {"error": f"Invalid relationship type. Allowed: {allowed}"}
    results = await run_query(
        FIND_RELATED,
        {"name": name, "relationship_type": relationship_type, "limit": min(limit, _MAX)},
    )
    return {"relationships": results, "count": len(results)}


@mcp.tool()
async def execute_query(cypher_query: str, parameters: dict | None = None) -> dict:
    """Execute a custom read-only Cypher query."""
    query_upper = cypher_query.upper().strip()
    write_keywords = ["CREATE", "MERGE", "DELETE", "DETACH", "SET", "REMOVE", "DROP"]
    for kw in write_keywords:
        if query_upper.startswith(kw) or f" {kw} " in query_upper:
            raise GraphQueryError(
                f"Write operation '{kw}' not allowed via execute_query tool",
                agent="graph_query",
            )
    results = await run_query(cypher_query, parameters or {})
    return {"results": results, "count": len(results)}


@mcp.tool()
async def get_subclasses(parent_name: str) -> dict:
    """Find all classes that inherit from a given class (up to 3 levels deep)."""
    results = await run_query(FIND_SUBCLASSES, {"parent_name": parent_name})
    return {"subclasses": results, "count": len(results)}


@mcp.tool()
async def find_by_decorator(decorator_name: str, entity_type: str = "both") -> dict:
    """Find classes or functions decorated with a specific decorator."""
    result: dict = {}
    if entity_type in ("class", "both"):
        result["classes"] = await run_query(GET_CLASSES_WITH_DECORATOR, {"decorator_name": decorator_name})
    if entity_type in ("function", "both"):
        result["functions"] = await run_query(GET_FUNCTIONS_WITH_DECORATOR, {"decorator_name": decorator_name})
    return result


@mcp.tool()
async def get_graph_statistics() -> dict:
    """Return node and relationship counts from the knowledge graph."""
    node_counts_raw = await run_query(GRAPH_STATISTICS)
    rel_counts_raw = await run_query(RELATIONSHIP_STATISTICS)
    return {
        "node_counts": {row["node_type"]: row["count"] for row in node_counts_raw if row["node_type"]},
        "relationship_counts": {row["relationship_type"]: row["count"] for row in rel_counts_raw},
    }


# ---------------------------------------------------------------------------
# Starlette app: SSE transport + /health endpoint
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


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "healthy", "agent": "graph_query"})


@asynccontextmanager
async def lifespan(app: Starlette):
    logger.info("graph_query_starting", port=settings.graph_query_port)
    await init_driver(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
    yield
    await close_driver()
    logger.info("graph_query_stopped")


app = Starlette(
    routes=[
        Route("/health", health),
        Route("/sse", handle_sse),
        Mount("/messages/", app=sse_transport.handle_post_message),
    ],
    lifespan=lifespan,
)


if __name__ == "__main__":
    uvicorn.run(
        "graph_query.main:app",
        host=settings.graph_query_host,
        port=settings.graph_query_port,
        reload=False,
    )
