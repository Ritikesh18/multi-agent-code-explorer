"""Tests for the Groq LLM client."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_complete_returns_text():
    """complete() should return the LLM response text."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "This is an analysis."
    mock_response.usage = MagicMock(total_tokens=50)

    with patch("code_analyst.services.groq_client.get_client") as mock_get_client:
        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
        mock_get_client.return_value = mock_client

        from code_analyst.services.groq_client import complete
        result = await complete("You are an analyst.", "Analyze this code.")
        assert result == "This is an analysis."


@pytest.mark.asyncio
async def test_complete_raises_llm_error_on_failure():
    """complete() should raise LLMError when API fails."""
    with patch("code_analyst.services.groq_client.get_client") as mock_get_client:
        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(side_effect=Exception("API error"))
        mock_get_client.return_value = mock_client

        from code_analyst.services.groq_client import complete
        from shared.exceptions import LLMError
        with pytest.raises(LLMError):
            await complete("system", "user")


@pytest.mark.asyncio
async def test_analyze_function_tool_not_found(tmp_path):
    """analyze_function tool returns error when function not found."""
    f = tmp_path / "empty.py"
    f.write_text("x = 1\n")

    with patch("code_analyst.main.complete", new=AsyncMock(return_value="analysis")):
        from code_analyst.main import analyze_function
        result = await analyze_function("nonexistent", str(f))
        assert "error" in result


@pytest.mark.asyncio
async def test_analyze_function_tool_success(tmp_path):
    """analyze_function returns analysis when function exists."""
    f = tmp_path / "funcs.py"
    f.write_text("def hello(name: str) -> str:\n    return f'Hello {name}'\n")

    with patch("code_analyst.main.complete", new=AsyncMock(return_value="This function greets someone.")):
        from code_analyst.main import analyze_function
        result = await analyze_function("hello", str(f))
        assert result["function"] == "hello"
        assert "analysis" in result
