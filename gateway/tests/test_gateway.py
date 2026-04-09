"""Tests for the FastAPI Gateway."""
import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport
from shared.models import OrchestrateResponse


MOCK_ORCHESTRATE_RESPONSE = OrchestrateResponse(
    answer="FastAPI is a modern, fast web framework for building APIs with Python.",
    session_id="test-session-123",
    agents_called=["graph_query", "code_analyst"],
    correlation_id="corr-abc-123",
)


@pytest.mark.asyncio
async def test_gateway_health():
    from gateway.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_chat_endpoint_success():
    with patch(
        "gateway.routers.chat.orchestrate",
        new=AsyncMock(return_value=MOCK_ORCHESTRATE_RESPONSE),
    ):
        from gateway.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/chat", json={"message": "What is FastAPI?"})
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data
    assert data["message"] == MOCK_ORCHESTRATE_RESPONSE.answer
    assert "session_id" in data


@pytest.mark.asyncio
async def test_chat_endpoint_with_session_id():
    with patch(
        "gateway.routers.chat.orchestrate",
        new=AsyncMock(return_value=MOCK_ORCHESTRATE_RESPONSE),
    ):
        from gateway.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/chat", json={
                "message": "How does routing work?",
                "session_id": "existing-session",
            })
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_chat_endpoint_agent_unavailable():
    from shared.exceptions import AgentUnavailableError
    with patch(
        "gateway.routers.chat.orchestrate",
        new=AsyncMock(side_effect=AgentUnavailableError("Orchestrator down", agent="orchestrator")),
    ):
        from gateway.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/chat", json={"message": "test"})
    assert resp.status_code == 503


@pytest.mark.asyncio
async def test_correlation_id_header():
    """Gateway should return X-Correlation-ID header."""
    with patch(
        "gateway.routers.chat.orchestrate",
        new=AsyncMock(return_value=MOCK_ORCHESTRATE_RESPONSE),
    ):
        from gateway.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/chat", json={"message": "test"})
    assert "x-correlation-id" in resp.headers


@pytest.mark.asyncio
async def test_index_endpoint():
    from shared.models import IndexJob, IndexJobStatus
    mock_job = IndexJob(job_id="job-123", status=IndexJobStatus.RUNNING)

    with patch(
        "gateway.routers.index.trigger_indexing",
        new=AsyncMock(return_value=mock_job),
    ):
        from gateway.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/index", json={"repo_url": "https://github.com/tiangolo/fastapi"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == "job-123"
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_get_index_status_not_found():
    with patch("gateway.routers.index.get_job", return_value=None):
        from gateway.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/index/status/nonexistent-job")
    assert resp.status_code == 404
