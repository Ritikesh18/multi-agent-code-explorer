"""Read source code from the cloned repository."""
import ast
from pathlib import Path

from shared.exceptions import ToolExecutionError
from shared.logging import get_logger

from code_analyst.config import settings

logger = get_logger(__name__)


def read_file(file_path: str) -> str:
    """Read raw source from a file in the cloned repo.

    Args:
        file_path: Absolute or repo-relative path.

    Returns:
        File contents as string.

    Raises:
        ToolExecutionError: If file not found.
    """
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(settings.repo_clone_path) / file_path
    if not path.exists():
        raise ToolExecutionError(
            f"File not found: {path}",
            tool="read_file",
            agent="code_analyst",
        )
    return path.read_text(encoding="utf-8", errors="ignore")


def extract_function_source(file_path: str, function_name: str) -> str | None:
    """Extract the source of a named function or method from a file.

    Args:
        file_path: Path to the Python file.
        function_name: Name of the function/method to extract.

    Returns:
        Function source code, or None if not found.
    """
    try:
        source = read_file(file_path)
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
                lines = source.splitlines()
                start = node.lineno - 1
                end = node.end_lineno
                return "\n".join(lines[start:end])
    except Exception as exc:
        logger.warning("extract_function_failed", file=file_path, func=function_name, error=str(exc))
    return None


def extract_class_source(file_path: str, class_name: str) -> str | None:
    """Extract the source of a named class from a file.

    Args:
        file_path: Path to the Python file.
        class_name: Name of the class to extract.

    Returns:
        Class source code, or None if not found.
    """
    try:
        source = read_file(file_path)
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                lines = source.splitlines()
                start = node.lineno - 1
                end = node.end_lineno
                return "\n".join(lines[start:end])
    except Exception as exc:
        logger.warning("extract_class_failed", file=file_path, cls=class_name, error=str(exc))
    return None


def get_snippet_with_context(file_path: str, line_number: int, context_lines: int = 10) -> str:
    """Get source lines around a specific line number.

    Args:
        file_path: Path to the Python file.
        line_number: Target line (1-indexed).
        context_lines: Lines before and after to include.

    Returns:
        Code snippet string with line numbers.
    """
    source = read_file(file_path)
    lines = source.splitlines()
    start = max(0, line_number - context_lines - 1)
    end = min(len(lines), line_number + context_lines)
    snippet_lines = []
    for i, line in enumerate(lines[start:end], start=start + 1):
        marker = ">>>" if i == line_number else "   "
        snippet_lines.append(f"{marker} {i:4d} | {line}")
    return "\n".join(snippet_lines)
