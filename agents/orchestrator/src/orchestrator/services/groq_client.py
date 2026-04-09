"""Groq LLM client for the Orchestrator (routing + synthesis)."""
import json

from groq import AsyncGroq
from shared.exceptions import LLMError
from shared.logging import get_logger
from shared.models import ChatMessage

from orchestrator.config import settings

logger = get_logger(__name__)

_client: AsyncGroq | None = None


def get_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=settings.groq_api_key)
    return _client


async def classify_query(query: str, history: list[ChatMessage]) -> dict:
    """Use LLM to classify a query and decide which agents to call.

    Returns:
        Dict with keys: intent, agents_needed, entities, reasoning
    """
    history_text = "\n".join(
        f"{msg.role.value}: {msg.content}" for msg in history[-6:]
    ) if history else "No prior conversation."

    system_prompt = """You are an orchestrator for a multi-agent system that answers questions about the FastAPI codebase.

Available agents:
- graph_query: For finding entities, relationships, inheritance, imports in the code graph
- code_analyst: For deep code understanding, explanations, pattern detection
- indexer: For checking indexing status (rarely needed)

Respond with JSON only:
{
  "intent": "simple_lookup|relationship_query|code_analysis|complex_synthesis",
  "agents_needed": ["graph_query", "code_analyst"],
  "entities": ["FastAPI", "APIRouter"],
  "graph_query_tools": ["find_entity|get_dependencies|get_dependents|trace_imports|find_related|execute_query|get_subclasses|find_by_decorator"],
  "code_analyst_tools": ["analyze_function|analyze_class|find_patterns|explain_implementation|compare_implementations"],
  "reasoning": "brief explanation"
}"""

    user_prompt = f"Recent conversation:\n{history_text}\n\nCurrent query: {query}"

    client = get_client()
    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=512,
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception as exc:
        logger.warning("classify_query_failed", error=str(exc))
        # Fallback: call both agents
        return {
            "intent": "complex_synthesis",
            "agents_needed": ["graph_query", "code_analyst"],
            "entities": [],
            "graph_query_tools": ["find_entity"],
            "code_analyst_tools": ["explain_implementation"],
            "reasoning": "fallback due to classification error",
        }


async def synthesize(
    query: str,
    agent_results: dict[str, str],
    history: list[ChatMessage],
) -> str:
    """Synthesize a final answer from multiple agent outputs.

    Args:
        query: Original user question.
        agent_results: Dict of agent_name → response text.
        history: Conversation history for context.

    Returns:
        Final synthesized answer.
    """
    history_text = "\n".join(
        f"{msg.role.value}: {msg.content}" for msg in history[-4:]
    ) if history else ""

    agent_context = "\n\n".join(
        f"### {agent.upper()} results:\n{result}"
        for agent, result in agent_results.items()
        if result
    )

    system_prompt = (
        "You are a helpful assistant that answers questions about the FastAPI codebase. "
        "Synthesize the provided agent results into a clear, accurate, well-structured answer. "
        "Use markdown for code blocks. Be concise but complete."
    )

    user_prompt = (
        f"{'Conversation context:' + chr(10) + history_text + chr(10) + chr(10) if history_text else ''}"
        f"User question: {query}\n\n"
        f"Agent results:\n{agent_context}\n\n"
        "Provide a clear, complete answer based on the agent results."
    )

    client = get_client()
    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=settings.groq_max_tokens,
            temperature=settings.groq_temperature,
        )
        return response.choices[0].message.content or "Unable to generate response."
    except Exception as exc:
        raise LLMError(f"Synthesis failed: {exc}", agent="orchestrator") from exc
