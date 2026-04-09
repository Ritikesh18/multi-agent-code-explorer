"""Graph router — knowledge graph statistics."""
import httpx
from fastapi import APIRouter, HTTPException
from shared.logging import get_logger

from gateway.config import settings

router = APIRouter(prefix="/api", tags=["graph"])
logger = get_logger(__name__)


@router.get("/graph/statistics")
async def graph_statistics() -> dict:
    """Return statistics about the Neo4j knowledge graph.

    Proxies the request to the Graph Query Agent.
    """
    graph_query_url = settings.orchestrator_url.replace("orchestrator:8000", "graph_query:8002")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{graph_query_url}/health")
            resp.raise_for_status()
        # Fetch stats via orchestrator chat
        async with httpx.AsyncClient(timeout=30.0) as client:
            import uuid
            resp = await client.post(
                f"{settings.orchestrator_url}/orchestrate",
                json={
                    "message": "Show me the graph statistics - how many nodes and relationships are in the database?",
                    "session_id": str(uuid.uuid4()),
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return {"statistics": data.get("answer", ""), "raw": data}
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail=f"Graph query agent unavailable: {exc}") from exc
