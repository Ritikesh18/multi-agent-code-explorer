"""Git service — clone and update the target repository."""
import asyncio
import os
from pathlib import Path

from git import InvalidGitRepositoryError, Repo
from shared.exceptions import IndexingError
from shared.logging import get_logger

logger = get_logger(__name__)


async def clone_or_pull(repo_url: str, clone_path: str) -> Path:
    """Clone the repo if it doesn't exist, otherwise pull latest changes.

    Args:
        repo_url: Remote repository URL.
        clone_path: Local filesystem path for the clone.

    Returns:
        Path to the local repository root.

    Raises:
        IndexingError: If git operations fail.
    """
    path = Path(clone_path)

    def _git_op() -> None:
        if path.exists():
            try:
                repo = Repo(path)
                origin = repo.remotes.origin
                origin.pull()
                logger.info("repo_pulled", path=str(path))
            except InvalidGitRepositoryError:
                # Directory exists but isn't a git repo — re-clone
                import shutil
                shutil.rmtree(path)
                Repo.clone_from(repo_url, path)
                logger.info("repo_cloned_fresh", url=repo_url, path=str(path))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            Repo.clone_from(repo_url, path)
            logger.info("repo_cloned", url=repo_url, path=str(path))

    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _git_op)
    except Exception as exc:
        raise IndexingError(
            f"Git operation failed for {repo_url}: {exc}",
            agent="indexer",
        ) from exc

    return path


def list_python_files(repo_path: str) -> list[str]:
    """Return all .py file paths inside the repository."""
    root = Path(repo_path)
    return [str(p) for p in root.rglob("*.py") if ".git" not in p.parts]
