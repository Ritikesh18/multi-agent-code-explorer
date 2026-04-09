"""Index router — trigger and monitor repository indexing."""
import uuid

from fastapi import APIRouter, HTTPException, Request
from shared.exceptions import AgentUnavailableError
from shared.logging import get_logger
from shared.models import IndexJob, IndexRequest

from gateway.services.job_store import get_job, trigger_indexing

router = APIRouter(prefix="/api", tags=["indexing"])
logger = get_logger(__name__)


@router.post("/index", response_model=IndexJob)
async def start_indexing(request: Request, body: IndexRequest) -> IndexJob:
    """Trigger repository indexing.

    Starts a background job to clone the FastAPI repo, parse ASTs,
    and populate the Neo4j knowledge graph.

    Returns a job ID for polling status.
    """
    cid = getattr(request.state, "correlation_id", None)
    try:
        job = await trigger_indexing(body, correlation_id=cid)
        return job
    except Exception as exc:
        logger.error("index_trigger_error", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/index/status/{job_id}", response_model=IndexJob)
async def get_index_status(job_id: str) -> IndexJob:
    """Get the status of an indexing job.

    Args:
        job_id: Job ID returned from POST /api/index.

    Returns:
        IndexJob with current status and stats.
    """
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return job
