"""Code Analyst Agent — MCP server with SSE transport + health endpoint."""
from contextlib import asynccontextmanager

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from shared.logging import configure_logging, get_logger
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from code_analyst.config import settings
from code_analyst.services.code_reader import (
    extract_class_source,
    extract_function_source,
    get_snippet_with_context,
    read_file,
)
from code_analyst.services.groq_client import complete

configure_logging("code_analyst", settings.log_level)
logger = get_logger(__name__)

mcp = FastMCP("code-analyst-agent")

_SYSTEM_BASE = (
    "You are an expert Python code analyst specializing in FastAPI internals. "
    "Provide clear, accurate, and concise technical explanations. "
    "When citing code, reference the actual source provided."
)


@mcp.tool()
async def analyze_function(function_name: str, file_path: str) -> dict:
    """Deeply analyze a function's logic, parameters, and behaviour."""
    source = extract_function_source(file_path, function_name)
    if source is None:
        return {"error": f"Function '{function_name}' not found in {file_path}"}
    analysis = await complete(
        system_prompt=_SYSTEM_BASE,
        user_prompt=(
            f"Analyze this Python function from the FastAPI codebase:\n\n"
            f"```python\n{source}\n```\n\n"
            "Explain: 1) What it does, 2) Parameters and their roles, "
            "3) Return value, 4) Key implementation details, 5) How it fits in FastAPI."
        ),
    )
    return {"function": function_name, "file_path": file_path, "source": source, "analysis": analysis}


@mcp.tool()
async def analyze_class(class_name: str, file_path: str) -> dict:
    """Provide comprehensive analysis of a class."""
    source = extract_class_source(file_path, class_name)
    if source is None:
        return {"error": f"Class '{class_name}' not found in {file_path}"}
    source_excerpt = source[:4000] + ("\n... [truncated]" if len(source) > 4000 else "")
    analysis = await complete(
        system_prompt=_SYSTEM_BASE,
        user_prompt=(
            f"Analyze this Python class from the FastAPI codebase:\n\n"
            f"```python\n{source_excerpt}\n```\n\n"
            "Explain: 1) Purpose and responsibility, 2) Key attributes and methods, "
            "3) Inheritance and design patterns, 4) How it's used in FastAPI."
        ),
    )
    return {"class": class_name, "file_path": file_path, "source": source_excerpt, "analysis": analysis}


@mcp.tool()
async def find_patterns(file_path: str) -> dict:
    """Detect design patterns used in a Python file."""
    source = read_file(file_path)
    source_excerpt = source[:5000] + ("\n... [truncated]" if len(source) > 5000 else "")
    analysis = await complete(
        system_prompt=_SYSTEM_BASE,
        user_prompt=(
            f"Identify design patterns in this FastAPI source file:\n\n"
            f"```python\n{source_excerpt}\n```\n\n"
            "List each pattern found with: name, location (class/function), "
            "and brief explanation of why it qualifies as that pattern."
        ),
    )
    return {"file_path": file_path, "patterns": analysis}


@mcp.tool()
async def get_code_snippet(file_path: str, line_number: int, context_lines: int = 10) -> dict:
    """Extract a code snippet with surrounding context."""
    snippet = get_snippet_with_context(file_path, line_number, context_lines)
    return {"file_path": file_path, "line_number": line_number, "snippet": snippet}


@mcp.tool()
async def explain_implementation(entity_name: str, file_path: str, entity_type: str = "function") -> dict:
    """Generate a plain-English explanation of how a piece of code works."""
    source = (
        extract_class_source(file_path, entity_name)
        if entity_type == "class"
        else extract_function_source(file_path, entity_name)
    )
    if source is None:
        return {"error": f"'{entity_name}' not found in {file_path}"}
    source_excerpt = source[:4000] + ("\n... [truncated]" if len(source) > 4000 else "")
    explanation = await complete(
        system_prompt=_SYSTEM_BASE,
        user_prompt=(
            f"Explain in plain English how this {entity_type} works:\n\n"
            f"```python\n{source_excerpt}\n```\n\n"
            "Write for a developer who is new to FastAPI internals. "
            "Cover the step-by-step execution flow."
        ),
    )
    return {"entity": entity_name, "entity_type": entity_type, "file_path": file_path, "explanation": explanation}


@mcp.tool()
async def compare_implementations(
    entity_a: str, file_path_a: str, entity_b: str, file_path_b: str, entity_type: str = "function"
) -> dict:
    """Compare two code entities highlighting similarities and differences."""
    extract = extract_function_source if entity_type == "function" else extract_class_source
    src_a = extract(file_path_a, entity_a)
    src_b = extract(file_path_b, entity_b)
    if src_a is None:
        return {"error": f"'{entity_a}' not found in {file_path_a}"}
    if src_b is None:
        return {"error": f"'{entity_b}' not found in {file_path_b}"}
    comparison = await complete(
        system_prompt=_SYSTEM_BASE,
        user_prompt=(
            f"Compare these two {entity_type}s from the FastAPI codebase:\n\n"
            f"**{entity_a}** ({file_path_a}):\n```python\n{src_a[:2000]}\n```\n\n"
            f"**{entity_b}** ({file_path_b}):\n```python\n{src_b[:2000]}\n```\n\n"
            "Provide: 1) Similarities, 2) Key differences, 3) When to use each."
        ),
    )
    return {"entity_a": entity_a, "entity_b": entity_b, "comparison": comparison}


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
    return JSONResponse({"status": "healthy", "agent": "code_analyst"})


@asynccontextmanager
async def lifespan(app: Starlette):
    logger.info("code_analyst_starting", port=settings.code_analyst_port)
    yield
    logger.info("code_analyst_stopped")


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
        "code_analyst.main:app",
        host=settings.code_analyst_host,
        port=settings.code_analyst_port,
        reload=False,
    )
