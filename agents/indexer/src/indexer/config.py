"""Indexer Agent configuration."""
from pydantic import Field
from shared.config import Neo4jSettings


class IndexerSettings(Neo4jSettings):
    """Settings for the Indexer Agent."""

    fastapi_repo_url: str = Field(
        default="https://github.com/tiangolo/fastapi",
        description="URL of the FastAPI repository to index",
    )
    repo_clone_path: str = Field(
        default="/data/fastapi-repo",
        description="Local path where the repo is cloned",
    )
    indexer_port: int = Field(default=8001)
    indexer_host: str = Field(default="0.0.0.0")


settings = IndexerSettings()
