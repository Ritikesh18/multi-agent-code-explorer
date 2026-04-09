"""MCP tool: parse_python_ast — extract AST from source code string."""
from indexer.services.ast_parser import parse_file
import tempfile
import os


def parse_python_ast(source_code: str, filename: str = "snippet.py") -> dict:
    """Parse Python source code and return extracted entities.

    Args:
        source_code: Raw Python source code.
        filename: Optional filename for error context.

    Returns:
        Dict with classes, functions, imports extracted from source.
    """
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(source_code)
        tmp_path = tmp.name

    try:
        module = parse_file(tmp_path)
        if module is None:
            return {"error": "Failed to parse source code", "classes": [], "functions": [], "imports": []}
        return {
            "file_path": filename,
            "docstring": module.docstring,
            "imports": module.imports,
            "classes": [
                {
                    "name": c.name,
                    "line_number": c.line_number,
                    "base_classes": c.base_classes,
                    "decorators": c.decorators,
                    "methods": [m.name for m in c.methods],
                    "docstring": c.docstring,
                }
                for c in module.classes
            ],
            "functions": [
                {
                    "name": f.name,
                    "line_number": f.line_number,
                    "is_async": f.is_async,
                    "decorators": f.decorators,
                    "parameters": f.parameters,
                    "docstring": f.docstring,
                }
                for f in module.functions
            ],
        }
    finally:
        os.unlink(tmp_path)
