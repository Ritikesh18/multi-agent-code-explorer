"""Code Analyst Agent configuration."""
from pydantic import Field
from shared.config import LLMSettings


class CodeAnalystSettings(LLMSettings):
    code_analyst_port: int = Field(default=8003)
    code_analyst_host: str = Field(default="0.0.0.0")
    repo_clone_path: str = Field(default="/data/fastapi-repo")


settings = CodeAnalystSettings()
