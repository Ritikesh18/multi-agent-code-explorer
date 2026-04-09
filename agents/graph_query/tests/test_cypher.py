"""Tests for the Graph Query Agent tools."""
import pytest
from unittest.mock import AsyncMock, patch

from graph_query.services.cypher_builder import FIND_ENTITY_BY_NAME, GET_DEPENDENCIES


def test_find_entity_query_contains_name():
    """FIND_ENTITY_BY_NAME query should use $name parameter."""
    assert "$name" in FIND_ENTITY_BY_NAME
    assert "MATCH" in FIND_ENTITY_BY_NAME


def test_get_dependencies_query():
    """GET_DEPENDENCIES should reference $name."""
    assert "$name" in GET_DEPENDENCIES


@pytest.mark.asyncio
async def test_find_entity_mocked():
    """Test find_entity tool with a mocked Neo4j client."""
    mock_results = [
        {"type": "Class", "name": "FastAPI", "file_path": "fastapi/applications.py",
         "line_number": 50, "docstring": "The main FastAPI class."}
    ]
    with patch("graph_query.main.run_query", new=AsyncMock(return_value=mock_results)):
        from graph_query.main import find_entity
        result = await find_entity("FastAPI")
        assert result["count"] == 1
        assert result["entities"][0]["name"] == "FastAPI"


@pytest.mark.asyncio
async def test_find_entity_empty():
    """find_entity with no results returns empty list."""
    with patch("graph_query.main.run_query", new=AsyncMock(return_value=[])):
        from graph_query.main import find_entity
        result = await find_entity("NonExistentThing")
        assert result["count"] == 0
        assert result["entities"] == []


@pytest.mark.asyncio
async def test_execute_query_rejects_write():
    """execute_query should reject write operations."""
    from graph_query.main import execute_query
    from shared.exceptions import GraphQueryError
    with pytest.raises(GraphQueryError):
        await execute_query("CREATE (n:Test {name: 'x'})")


@pytest.mark.asyncio
async def test_execute_query_rejects_merge():
    from graph_query.main import execute_query
    from shared.exceptions import GraphQueryError
    with pytest.raises(GraphQueryError):
        await execute_query("MERGE (n:Test {name: 'x'})")


@pytest.mark.asyncio
async def test_execute_query_allows_match():
    """execute_query should allow MATCH queries."""
    mock_results = [{"n": "something"}]
    with patch("graph_query.main.run_query", new=AsyncMock(return_value=mock_results)):
        from graph_query.main import execute_query
        result = await execute_query("MATCH (n) RETURN n LIMIT 1")
        assert result["count"] == 1


@pytest.mark.asyncio
async def test_get_dependents_not_found():
    """get_dependents returns error when entity not found."""
    with patch("graph_query.main.run_query", new=AsyncMock(return_value=[])):
        from graph_query.main import get_dependents
        result = await get_dependents("UnknownEntity")
        assert "error" in result


@pytest.mark.asyncio
async def test_get_subclasses():
    mock_results = [
        {"name": "APIRouter", "file_path": "fastapi/routing.py"},
    ]
    with patch("graph_query.main.run_query", new=AsyncMock(return_value=mock_results)):
        from graph_query.main import get_subclasses
        result = await get_subclasses("Routable")
        assert result["count"] == 1
