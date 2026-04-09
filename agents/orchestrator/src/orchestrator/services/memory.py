"""Session-based conversation memory store."""
import asyncio
from datetime import datetime, timedelta

from shared.logging import get_logger
from shared.models import ChatMessage, MessageRole

from orchestrator.config import settings

logger = get_logger(__name__)

# session_id → {"messages": [...], "last_access": datetime}
_sessions: dict[str, dict] = {}
_cleanup_task: asyncio.Task | None = None


def get_or_create_session(session_id: str) -> list[ChatMessage]:
    """Return the message history for a session, creating it if needed."""
    if session_id not in _sessions:
        _sessions[session_id] = {"messages": [], "last_access": datetime.utcnow()}
        logger.info("session_created", session_id=session_id)
    else:
        _sessions[session_id]["last_access"] = datetime.utcnow()
    return _sessions[session_id]["messages"]


def append_message(session_id: str, role: MessageRole, content: str) -> None:
    """Append a message to a session's history."""
    history = get_or_create_session(session_id)
    history.append(ChatMessage(role=role, content=content))
    # Trim to max history length
    max_msgs = settings.max_history_messages
    if len(history) > max_msgs:
        _sessions[session_id]["messages"] = history[-max_msgs:]


def get_history(session_id: str) -> list[ChatMessage]:
    """Return conversation history for a session."""
    if session_id not in _sessions:
        return []
    _sessions[session_id]["last_access"] = datetime.utcnow()
    return _sessions[session_id]["messages"]


def delete_session(session_id: str) -> bool:
    """Delete a session. Returns True if it existed."""
    existed = session_id in _sessions
    _sessions.pop(session_id, None)
    return existed


async def _cleanup_loop() -> None:
    """Background task: remove sessions older than TTL."""
    while True:
        await asyncio.sleep(300)  # Run every 5 minutes
        cutoff = datetime.utcnow() - timedelta(seconds=settings.session_ttl_seconds)
        expired = [sid for sid, data in _sessions.items() if data["last_access"] < cutoff]
        for sid in expired:
            del _sessions[sid]
            logger.info("session_expired", session_id=sid)


def start_cleanup() -> None:
    """Start the background cleanup task."""
    global _cleanup_task
    _cleanup_task = asyncio.create_task(_cleanup_loop())


def stop_cleanup() -> None:
    """Cancel the background cleanup task."""
    global _cleanup_task
    if _cleanup_task:
        _cleanup_task.cancel()
        _cleanup_task = None
