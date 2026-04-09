"""Indexer Agent — MCP server with SSE transport + health endpoint."""
from contextlib import asynccontextmanager

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from shared.logging import configure_logging, get_logger
from shared.neo4j_client import close_driver, ensure_schema, init_driver
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from indexer.config import settings
from indexer.tools.extract_entities import extract_entities
from indexer.tools.get_status import get_status
from indexer.tools.index_file import index_file
from indexer.tools.index_repository import create_job
from indexer.tools.parse_ast import parse_python_ast

configure_logging("indexer", settings.log_level)
logger = get_logger(__name__)

mcp = FastMCP("indexer-agent")


@mcp.tool()
async def index_repository(
    repo_url: str = settings.fastapi_repo_url,
    incremental: bool = False,
) -> dict:
    """Trigger full or incremental repository indexing."""
    job = create_job(repo_url, settings.repo_clone_path)
    return job.model_dump(mode="json")


@mcp.tool()
async def index_single_file(file_path: str) -> dict:
    """Index a single Python file into Neo4j."""
    return await index_file(file_path)


@mcp.tool()
async def parse_python_source(source_code: str, filename: str = "snippet.py") -> dict:
    """Parse Python source code and return extracted AST entities."""
    return parse_python_ast(source_code, filename)


@mcp.tool()
async def extract_file_entities(file_path: str, persist: bool = True) -> dict:
    """Extract and optionally persist entities from a Python file."""
    return await extract_entities(file_path, persist)


@mcp.tool()
async def get_index_status(job_id: str | None = None) -> dict:
    """Get the status of indexing jobs."""
    return get_status(job_id)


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
    return JSONResponse({"status": "healthy", "agent": "indexer"})


@asynccontextmanager
async def lifespan(app: Starlette):
    logger.info("indexer_starting", port=settings.indexer_port)
    await init_driver(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
    await ensure_schema()
    yield
    await close_driver()
    logger.info("indexer_stopped")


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
        "indexer.main:app",
        host=settings.indexer_host,
        port=settings.indexer_port,
        reload=False,
    )
