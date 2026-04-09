"""MCP tool: index_repository — full repo clone + indexing."""
import asyncio
import uuid
from datetime import datetime

from shared.exceptions import IndexingError
from shared.logging import get_logger
from shared.models import IndexJob, IndexJobStatus

from indexer.services.ast_parser import parse_file
from indexer.services.git_service import clone_or_pull, list_python_files
from indexer.services.graph_writer import write_calls, write_module

logger = get_logger(__name__)

# In-memory job store (shared via module-level dict)
_jobs: dict[str, IndexJob] = {}


async def run_indexing(job_id: str, repo_url: str, clone_path: str) -> None:
    """Background coroutine that performs full indexing."""
    job = _jobs[job_id]
    job.status = IndexJobStatus.RUNNING
    stats: dict[str, int] = {"files_total": 0, "files_parsed": 0, "files_failed": 0, "entities": 0}

    try:
        await clone_or_pull(repo_url, clone_path)
        py_files = list_python_files(clone_path)
        stats["files_total"] = len(py_files)

        # Pass 1 — index all nodes (modules, classes, functions, methods, etc.)
        parsed_modules = []
        for file_path in py_files:
            module = parse_file(file_path)
            if module is None:
                stats["files_failed"] += 1
                continue
            try:
                await write_module(module)
                parsed_modules.append(module)
                stats["files_parsed"] += 1
                stats["entities"] += len(module.classes) + len(module.functions)
            except Exception as exc:
                logger.warning("write_module_failed", file=file_path, error=str(exc))
                stats["files_failed"] += 1

        # Pass 2 — write CALLS relationships now that all nodes exist
        calls_written = 0
        for module in parsed_modules:
            try:
                calls_written += await write_calls(module)
            except Exception as exc:
                logger.warning("write_calls_failed", file=module.file_path, error=str(exc))
        stats["calls_relationships"] = calls_written
        logger.info("calls_indexed", total=calls_written)

        job.status = IndexJobStatus.COMPLETED
        job.completed_at = datetime.utcnow()
        job.stats = stats
        logger.info("indexing_complete", job_id=job_id, **stats)

    except IndexingError as exc:
        job.status = IndexJobStatus.FAILED
        job.error = str(exc)
        job.completed_at = datetime.utcnow()
        logger.error("indexing_failed", job_id=job_id, error=str(exc))


def create_job(repo_url: str, clone_path: str) -> IndexJob:
    """Create an indexing job and schedule it as a background task."""
    job_id = str(uuid.uuid4())
    job = IndexJob(job_id=job_id)
    _jobs[job_id] = job
    asyncio.create_task(run_indexing(job_id, repo_url, clone_path))
    logger.info("indexing_job_created", job_id=job_id, repo_url=repo_url)
    return job


def get_job(job_id: str) -> IndexJob | None:
    """Return a job by ID or None."""
    return _jobs.get(job_id)


def list_jobs() -> list[IndexJob]:
    """Return all jobs."""
    return list(_jobs.values())
