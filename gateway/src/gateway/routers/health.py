"""Health router — system health checks."""
from fastapi import APIRouter
from shared.logging import get_logger

from gateway.services.orchestrator_client import get_agents_health

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


@router.get("/health")
async def gateway_health() -> dict:
    """Gateway health check."""
    return {"status": "healthy", "service": "gateway"}


@router.get("/api/agents/health")
async def agents_health() -> dict:
    """Health status of all agents in the system."""
    return await get_agents_health()
