"""MCP tool: index_file — index a single file into Neo4j."""
from pathlib import Path

from shared.exceptions import IndexingError
from shared.logging import get_logger

from indexer.services.ast_parser import parse_file
from indexer.services.graph_writer import write_module

logger = get_logger(__name__)


async def index_file(file_path: str) -> dict:
    """Parse and index a single Python file into Neo4j.

    Args:
        file_path: Absolute path to the Python file.

    Returns:
        Result summary dict.

    Raises:
        IndexingError: If the file cannot be indexed.
    """
    if not Path(file_path).exists():
        raise IndexingError(f"File not found: {file_path}", agent="indexer")

    module = parse_file(file_path)
    if module is None:
        raise IndexingError(f"Failed to parse {file_path}", agent="indexer")

    await write_module(module)
    logger.info("file_indexed", file=file_path)

    return {
        "status": "success",
        "file_path": file_path,
        "classes": len(module.classes),
        "functions": len(module.functions),
        "imports": len(module.imports),
    }
