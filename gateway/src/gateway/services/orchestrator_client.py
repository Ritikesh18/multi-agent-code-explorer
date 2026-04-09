"""HTTP client for the Orchestrator service."""
import httpx
from shared.exceptions import AgentUnavailableError
from shared.logging import get_logger
from shared.models import OrchestrateRequest, OrchestrateResponse

from gateway.config import settings

logger = get_logger(__name__)


async def orchestrate(
    message: str,
    session_id: str,
    correlation_id: str | None = None,
) -> OrchestrateResponse:
    """Send a message to the Orchestrator and return its response.

    Args:
        message: User's question.
        session_id: Session identifier.
        correlation_id: Propagated correlation ID.

    Returns:
        OrchestrateResponse from the orchestrator.

    Raises:
        AgentUnavailableError: If the orchestrator cannot be reached.
    """
    payload = OrchestrateRequest(
        message=message,
        session_id=session_id,
        correlation_id=correlation_id,
    )
    headers = {}
    if correlation_id:
        headers["X-Correlation-ID"] = correlation_id

    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            resp = await client.post(
                f"{settings.orchestrator_url}/orchestrate",
                json=payload.model_dump(mode="json"),
                headers=headers,
            )
            resp.raise_for_status()
            return OrchestrateResponse.model_validate(resp.json())
    except httpx.TimeoutException as exc:
        raise AgentUnavailableError(
            "Orchestrator request timed out", agent="orchestrator"
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise AgentUnavailableError(
            f"Orchestrator returned {exc.response.status_code}: {exc.response.text}",
            agent="orchestrator",
        ) from exc
    except Exception as exc:
        raise AgentUnavailableError(
            f"Orchestrator unreachable: {exc}", agent="orchestrator"
        ) from exc


async def get_agents_health() -> dict:
    """Fetch health of all sub-agents from the orchestrator."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{settings.orchestrator_url}/agents/health")
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        return {"overall": "unknown", "error": str(exc), "agents": []}


async def get_graph_statistics() -> dict:
    """Fetch graph statistics via orchestrator → graph_query agent."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{settings.orchestrator_url.replace(':8000', ':8002')}/mcp/tools/get_graph_statistics")
            resp.raise_for_status()
            return resp.json()
    except Exception:
        # Fallback: ask via chat
        return {"error": "Statistics endpoint not available directly"}
