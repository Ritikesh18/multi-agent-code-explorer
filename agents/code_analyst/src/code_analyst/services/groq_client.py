"""Groq LLM client wrapper for code analysis."""
from groq import AsyncGroq
from shared.exceptions import LLMError
from shared.logging import get_logger

from code_analyst.config import settings

logger = get_logger(__name__)

_client: AsyncGroq | None = None


def get_client() -> AsyncGroq:
    """Return the singleton Groq async client."""
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=settings.groq_api_key)
    return _client


async def complete(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int | None = None,
) -> str:
    """Call the Groq LLM and return the text response.

    Args:
        system_prompt: System context for the LLM.
        user_prompt: User query / code to analyse.
        max_tokens: Override max tokens (defaults to settings value).

    Returns:
        LLM response text.

    Raises:
        LLMError: If the API call fails.
    """
    client = get_client()
    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens or settings.groq_max_tokens,
            temperature=settings.groq_temperature,
        )
        content = response.choices[0].message.content or ""
        logger.debug("llm_response", tokens=response.usage.total_tokens if response.usage else 0)
        return content
    except Exception as exc:
        raise LLMError(f"Groq API error: {exc}", agent="code_analyst") from exc
