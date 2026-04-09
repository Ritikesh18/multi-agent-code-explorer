"""Tests for the Orchestrator API."""
import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_health_endpoint():
    from orchestrator.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_orchestrate_endpoint():
    """POST /orchestrate should return a synthesized answer."""
    mock_classify = AsyncMock(return_value={
        "intent": "simple_lookup",
        "agents_needed": ["graph_query"],
        "entities": ["FastAPI"],
        "graph_query_tools": ["find_entity"],
        "code_analyst_tools": [],
        "reasoning": "simple lookup",
    })
    mock_call_tool = AsyncMock(return_value={"entities": [], "count": 0})
    mock_synthesize = AsyncMock(return_value="FastAPI is a modern web framework.")

    with (
        patch("orchestrator.main.classify_query", mock_classify),
        patch("orchestrator.main.call_tool", mock_call_tool),
        patch("orchestrator.main.synthesize", mock_synthesize),
    ):
        from orchestrator.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/orchestrate", json={
                "message": "What is FastAPI?",
                "session_id": "test-session-001",
            })
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert data["answer"] == "FastAPI is a modern web framework."


@pytest.mark.asyncio
async def test_get_session_history():
    from orchestrator.main import app
    from orchestrator.services.memory import append_message
    from shared.models import MessageRole

    append_message("test-get-session", MessageRole.USER, "hello")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/sessions/test-get-session")
    assert resp.status_code == 200
    data = resp.json()
    assert "messages" in data
    assert len(data["messages"]) >= 1


@pytest.mark.asyncio
async def test_clear_session():
    from orchestrator.main import app
    from orchestrator.services.memory import append_message
    from shared.models import MessageRole

    append_message("session-to-clear", MessageRole.USER, "msg")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.delete("/sessions/session-to-clear")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True
