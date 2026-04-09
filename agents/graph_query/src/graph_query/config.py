"""Graph Query Agent configuration."""
from pydantic import Field
from shared.config import Neo4jSettings


class GraphQuerySettings(Neo4jSettings):
    graph_query_port: int = Field(default=8002)
    graph_query_host: str = Field(default="0.0.0.0")
    max_query_results: int = Field(default=100)


settings = GraphQuerySettings()
