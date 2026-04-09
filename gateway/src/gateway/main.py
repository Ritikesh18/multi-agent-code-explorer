"""FastAPI Gateway — external-facing API for the multi-agent system."""
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from shared.logging import configure_logging, get_logger

from gateway.config import settings
from gateway.middleware import CorrelationIDMiddleware
from gateway.routers.chat import router as chat_router
from gateway.routers.chat import ws_router
from gateway.routers.graph import router as graph_router
from gateway.routers.health import router as health_router
from gateway.routers.index import router as index_router

configure_logging("gateway", settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("gateway_starting", port=settings.gateway_port)
    yield
    logger.info("gateway_stopped")


app = FastAPI(
    title="FastAPI Codebase Chat Gateway",
    description=(
        "External-facing API for a multi-agent system that answers questions "
        "about the FastAPI open-source codebase using MCP agents and a Neo4j knowledge graph."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(CorrelationIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(health_router)
app.include_router(chat_router)
app.include_router(ws_router)
app.include_router(index_router)
app.include_router(graph_router)


if __name__ == "__main__":
    uvicorn.run(
        "gateway.main:app",
        host=settings.gateway_host,
        port=settings.gateway_port,
        reload=False,
    )
