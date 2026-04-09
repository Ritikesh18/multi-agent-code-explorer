"""Tests for the conversation memory service."""
import pytest
from shared.models import MessageRole
from orchestrator.services.memory import (
    get_or_create_session,
    append_message,
    get_history,
    delete_session,
)


def test_create_session():
    history = get_or_create_session("session-001")
    assert isinstance(history, list)


def test_append_and_get_history():
    append_message("session-002", MessageRole.USER, "Hello")
    append_message("session-002", MessageRole.ASSISTANT, "Hi there!")
    history = get_history("session-002")
    assert len(history) == 2
    assert history[0].role == MessageRole.USER
    assert history[0].content == "Hello"
    assert history[1].role == MessageRole.ASSISTANT


def test_get_history_empty_session():
    history = get_history("nonexistent-session-xyz")
    assert history == []


def test_delete_session():
    append_message("session-to-delete", MessageRole.USER, "msg")
    assert delete_session("session-to-delete") is True
    assert get_history("session-to-delete") == []


def test_delete_nonexistent_session():
    assert delete_session("never-existed-xyz") is False


def test_max_history_trimming():
    """History should be trimmed to max_history_messages."""
    from orchestrator.config import settings
    sid = "session-trim-test"
    for i in range(settings.max_history_messages + 5):
        append_message(sid, MessageRole.USER, f"Message {i}")
    history = get_history(sid)
    assert len(history) <= settings.max_history_messages
