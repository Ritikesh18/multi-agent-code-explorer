"""Chat router — REST and WebSocket endpoints."""
import json
import uuid

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from shared.exceptions import AgentUnavailableError
from shared.logging import get_logger
from shared.models import ChatRequest, ChatResponse

from gateway.services.orchestrator_client import orchestrate

router = APIRouter(prefix="/api", tags=["chat"])
logger = get_logger(__name__)


@router.post("/chat", response_model=ChatResponse)
async def chat(request: Request, body: ChatRequest) -> ChatResponse:
    """Send a message and receive an AI response about the FastAPI codebase.

    - Creates a new session if `session_id` is not provided.
    - Maintains multi-turn conversation history per session.
    """
    session_id = body.session_id or str(uuid.uuid4())
    cid = getattr(request.state, "correlation_id", None)

    try:
        response = await orchestrate(body.message, session_id, correlation_id=cid)
        return ChatResponse(
            session_id=session_id,
            message=response.answer,
            agent_trace=response.agents_called,
            correlation_id=response.correlation_id,
        )
    except AgentUnavailableError as exc:
        logger.error("chat_agent_error", error=str(exc), session_id=session_id)
        raise HTTPException(status_code=503, detail=f"Agent unavailable: {exc}") from exc
    except Exception as exc:
        logger.error("chat_error", error=str(exc), session_id=session_id)
        raise HTTPException(status_code=500, detail="Internal server error") from exc


ws_router = APIRouter(tags=["websocket"])


@ws_router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket) -> None:
    """WebSocket endpoint for real-time chat.

    Send JSON: {"message": "...", "session_id": "..."}
    Receive JSON: {"message": "...", "session_id": "...", "agent_trace": [...]}
    """
    await websocket.accept()
    session_id = str(uuid.uuid4())
    logger.info("websocket_connected", session_id=session_id)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                message = data.get("message", "")
                if not message:
                    await websocket.send_json({"error": "Empty message"})
                    continue
                # Use client-provided session_id if given
                session_id = data.get("session_id", session_id)
            except json.JSONDecodeError:
                message = raw
            except Exception as exc:
                await websocket.send_json({"error": str(exc)})
                continue

            try:
                response = await orchestrate(message, session_id)
                await websocket.send_json({
                    "message": response.answer,
                    "session_id": session_id,
                    "agent_trace": response.agents_called,
                    "correlation_id": response.correlation_id,
                })
            except AgentUnavailableError as exc:
                await websocket.send_json({"error": f"Agent unavailable: {exc}"})
            except Exception as exc:
                await websocket.send_json({"error": "Internal server error"})
                logger.error("websocket_error", error=str(exc))

    except WebSocketDisconnect:
        logger.info("websocket_disconnected", session_id=session_id)
