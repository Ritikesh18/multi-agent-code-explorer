"""In-memory job tracking for indexing operations."""
import uuid
from datetime import datetime

import httpx
from shared.models import IndexJob, IndexJobStatus, IndexRequest
from shared.logging import get_logger

from gateway.config import settings

logger = get_logger(__name__)

_jobs: dict[str, IndexJob] = {}


async def trigger_indexing(req: IndexRequest, correlation_id: str | None = None) -> IndexJob:
    """Trigger a repository indexing job via the Indexer Agent.

    Args:
        req: Indexing request with repo_url and incremental flag.
        correlation_id: For tracing.

    Returns:
        IndexJob with job_id for status polling.
    """
    # Forward to the indexer agent directly (via orchestrator or direct)
    indexer_url = settings.orchestrator_url.replace("orchestrator:8000", "indexer:8001")
    headers = {"X-Correlation-ID": correlation_id} if correlation_id else {}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Call the indexer's MCP tool via a direct HTTP call if available,
            # or use orchestrator as proxy
            resp = await client.post(
                f"{settings.orchestrator_url}/orchestrate",
                json={
                    "message": f"Index the repository at {req.repo_url}",
                    "session_id": str(uuid.uuid4()),
                },
                headers=headers,
            )
            # Create a local tracking job
            job = IndexJob(job_id=str(uuid.uuid4()), status=IndexJobStatus.RUNNING)
            _jobs[job.job_id] = job
            logger.info("indexing_triggered", job_id=job.job_id, repo_url=req.repo_url)
            return job
    except Exception as exc:
        job = IndexJob(
            job_id=str(uuid.uuid4()),
            status=IndexJobStatus.FAILED,
            error=str(exc),
            completed_at=datetime.utcnow(),
        )
        _jobs[job.job_id] = job
        logger.error("indexing_trigger_failed", error=str(exc))
        return job


def get_job(job_id: str) -> IndexJob | None:
    """Return a job by ID."""
    return _jobs.get(job_id)
