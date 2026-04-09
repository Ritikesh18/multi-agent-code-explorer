"""Python AST parser — extracts code entities and relationships from .py files."""
import ast
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ParsedModule:
    file_path: str
    name: str
    docstring: str | None
    imports: list[dict[str, str]]
    classes: list["ParsedClass"]
    functions: list["ParsedFunction"]


@dataclass
class ParsedClass:
    name: str
    file_path: str
    line_number: int
    docstring: str | None
    base_classes: list[str]
    decorators: list[str]
    methods: list["ParsedFunction"]


@dataclass
class ParsedFunction:
    name: str
    file_path: str
    line_number: int
    docstring: str | None
    signature: str
    is_async: bool
    decorators: list[str]
    parameters: list[dict[str, str]]
    calls: list[str] = field(default_factory=list)


def _get_docstring(node: ast.AST) -> str | None:
    """Extract docstring from a class or function node."""
    if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
        return ast.get_docstring(node)
    return None


def _get_decorators(node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Extract decorator names from a node."""
    decorators = []
    for dec in node.decorator_list:
        if isinstance(dec, ast.Name):
            decorators.append(dec.id)
        elif isinstance(dec, ast.Attribute):
            decorators.append(f"{ast.unparse(dec)}")
        elif isinstance(dec, ast.Call):
            decorators.append(ast.unparse(dec.func))
    return decorators


def _get_parameters(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict[str, str]]:
    """Extract parameter names and type hints from a function node."""
    params = []
    args = node.args
    for arg in args.args + args.posonlyargs + args.kwonlyargs:
        annotation = ast.unparse(arg.annotation) if arg.annotation else None
        params.append({"name": arg.arg, "type_hint": annotation or ""})
    if args.vararg:
        params.append({"name": f"*{args.vararg.arg}", "type_hint": ""})
    if args.kwarg:
        params.append({"name": f"**{args.kwarg.arg}", "type_hint": ""})
    return params


def _get_function_calls(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Extract names of functions called within a function body."""
    calls = []
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name):
                calls.append(child.func.id)
            elif isinstance(child.func, ast.Attribute):
                calls.append(child.func.attr)
    return list(set(calls))


def _parse_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef, file_path: str
) -> ParsedFunction:
    return ParsedFunction(
        name=node.name,
        file_path=file_path,
        line_number=node.lineno,
        docstring=_get_docstring(node),
        signature=ast.unparse(node),
        is_async=isinstance(node, ast.AsyncFunctionDef),
        decorators=_get_decorators(node),
        parameters=_get_parameters(node),
        calls=_get_function_calls(node),
    )


def _parse_class(node: ast.ClassDef, file_path: str) -> ParsedClass:
    base_classes = []
    for base in node.bases:
        base_classes.append(ast.unparse(base))

    methods = []
    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(_parse_function(item, file_path))

    return ParsedClass(
        name=node.name,
        file_path=file_path,
        line_number=node.lineno,
        docstring=_get_docstring(node),
        base_classes=base_classes,
        decorators=_get_decorators(node),
        methods=methods,
    )


def parse_file(file_path: str) -> ParsedModule | None:
    """Parse a Python source file into structured entities.

    Returns:
        ParsedModule or None if the file cannot be parsed.
    """
    try:
        source = Path(file_path).read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(source, filename=file_path)
    except SyntaxError as exc:
        logger.warning("ast_parse_failed", file=file_path, error=str(exc))
        return None
    except OSError as exc:
        logger.warning("file_read_failed", file=file_path, error=str(exc))
        return None

    module_name = os.path.splitext(os.path.basename(file_path))[0]

    imports: list[dict[str, str]] = []
    classes: list[ParsedClass] = []
    functions: list[ParsedFunction] = []

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append({"module": alias.name, "alias": alias.asname or ""})
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                imports.append({"module": f"{module}.{alias.name}", "alias": alias.asname or ""})
        elif isinstance(node, ast.ClassDef):
            classes.append(_parse_class(node, file_path))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_parse_function(node, file_path))

    return ParsedModule(
        file_path=file_path,
        name=module_name,
        docstring=_get_docstring(tree),
        imports=imports,
        classes=classes,
        functions=functions,
    )
