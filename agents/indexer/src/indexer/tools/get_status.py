"""MCP tool: get_index_status — report indexing progress."""
from shared.models import IndexJob, IndexJobStatus

from indexer.tools.index_repository import get_job, list_jobs


def get_status(job_id: str | None = None) -> dict:
    """Return status of a specific job or a summary of all jobs.

    Args:
        job_id: Optional job ID. If None, returns summary of all jobs.

    Returns:
        Status dict.
    """
    if job_id:
        job = get_job(job_id)
        if job is None:
            return {"error": f"Job {job_id} not found"}
        return job.model_dump(mode="json")

    jobs = list_jobs()
    return {
        "total": len(jobs),
        "pending": sum(1 for j in jobs if j.status == IndexJobStatus.PENDING),
        "running": sum(1 for j in jobs if j.status == IndexJobStatus.RUNNING),
        "completed": sum(1 for j in jobs if j.status == IndexJobStatus.COMPLETED),
        "failed": sum(1 for j in jobs if j.status == IndexJobStatus.FAILED),
        "jobs": [j.model_dump(mode="json") for j in jobs],
    }
