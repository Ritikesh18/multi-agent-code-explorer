"""MCP tool: extract_entities — identify code entities and relationships from a file path."""
from pathlib import Path

from shared.neo4j_client import run_query

from indexer.services.ast_parser import parse_file
from indexer.services.graph_writer import write_module


async def extract_entities(file_path: str, persist: bool = True) -> dict:
    """Extract entities from a file and optionally persist to Neo4j.

    Args:
        file_path: Absolute path to a Python file.
        persist: If True, write entities to Neo4j graph.

    Returns:
        Summary of extracted entities.
    """
    if not Path(file_path).exists():
        return {"error": f"File not found: {file_path}"}

    module = parse_file(file_path)
    if module is None:
        return {"error": f"Failed to parse {file_path}"}

    if persist:
        await write_module(module)

    return {
        "file_path": file_path,
        "module_name": module.name,
        "classes_count": len(module.classes),
        "functions_count": len(module.functions),
        "imports_count": len(module.imports),
        "classes": [c.name for c in module.classes],
        "functions": [f.name for f in module.functions],
    }
