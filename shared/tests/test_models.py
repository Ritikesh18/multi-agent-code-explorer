"""Tests for shared Pydantic models."""
import pytest
from shared.models import (
    ChatMessage, ChatRequest, ChatResponse, MessageRole,
    IndexJob, IndexJobStatus, GraphStats,
)


def test_chat_message_creation():
    msg = ChatMessage(role=MessageRole.USER, content="Hello")
    assert msg.role == MessageRole.USER
    assert msg.content == "Hello"


def test_chat_request_validation():
    req = ChatRequest(message="What is FastAPI?")
    assert req.message == "What is FastAPI?"
    assert req.session_id is None


def test_chat_request_empty_message_fails():
    with pytest.raises(Exception):
        ChatRequest(message="")


def test_chat_response():
    resp = ChatResponse(session_id="abc", message="FastAPI is great")
    assert resp.session_id == "abc"
    assert resp.agent_trace == []


def test_index_job_defaults():
    job = IndexJob(job_id="test-123")
    assert job.status == IndexJobStatus.PENDING
    assert job.error is None
    assert job.stats == {}


def test_graph_stats():
    stats = GraphStats(
        node_counts={"Class": 10, "Function": 50},
        total_files_indexed=5,
    )
    assert stats.node_counts["Class"] == 10
    assert stats.total_files_indexed == 5
