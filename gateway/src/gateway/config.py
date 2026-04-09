"""Gateway configuration."""
from pydantic import Field
from shared.config import BaseServiceSettings


class GatewaySettings(BaseServiceSettings):
    gateway_port: int = Field(default=8080)
    gateway_host: str = Field(default="0.0.0.0")
    orchestrator_url: str = Field(default="http://orchestrator:8000")
    request_timeout_seconds: int = Field(default=120)


settings = GatewaySettings()
