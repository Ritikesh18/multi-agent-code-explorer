"""Write parsed AST entities to the Neo4j knowledge graph."""
from shared.logging import get_logger
from shared.neo4j_client import run_write_query

from indexer.services.ast_parser import ParsedClass, ParsedFunction, ParsedModule

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Merge queries (MERGE = upsert on the node key)
# ---------------------------------------------------------------------------

_MERGE_MODULE = """
MERGE (m:Module {file_path: $file_path})
SET m.name = $name, m.docstring = $docstring
RETURN m
"""

_MERGE_CLASS = """
MERGE (c:Class {name: $name, file_path: $file_path})
SET c.line_number = $line_number,
    c.docstring   = $docstring,
    c.decorators  = $decorators
RETURN c
"""

_MERGE_FUNCTION = """
MERGE (f:Function {name: $name, file_path: $file_path})
SET f.line_number = $line_number,
    f.docstring   = $docstring,
    f.is_async    = $is_async,
    f.signature   = $signature,
    f.decorators  = $decorators
RETURN f
"""

_MERGE_METHOD = """
MERGE (mt:Method {name: $name, file_path: $file_path, class_name: $class_name})
SET mt.line_number = $line_number,
    mt.docstring   = $docstring,
    mt.is_async    = $is_async,
    mt.signature   = $signature,
    mt.decorators  = $decorators
RETURN mt
"""

_MERGE_MODULE_CONTAINS_CLASS = """
MATCH (m:Module {file_path: $file_path})
MATCH (c:Class {name: $class_name, file_path: $file_path})
MERGE (m)-[:CONTAINS]->(c)
"""

_MERGE_MODULE_CONTAINS_FUNCTION = """
MATCH (m:Module {file_path: $file_path})
MATCH (f:Function {name: $func_name, file_path: $file_path})
MERGE (m)-[:CONTAINS]->(f)
"""

_MERGE_CLASS_CONTAINS_METHOD = """
MATCH (c:Class {name: $class_name, file_path: $file_path})
MATCH (mt:Method {name: $method_name, file_path: $file_path, class_name: $class_name})
MERGE (c)-[:CONTAINS]->(mt)
"""

_MERGE_INHERITANCE = """
MATCH (child:Class {name: $child_name, file_path: $child_file})
MERGE (parent:Class {name: $parent_name, file_path: $parent_file})
MERGE (child)-[:INHERITS_FROM]->(parent)
"""

_MERGE_IMPORT = """
MATCH (m:Module {file_path: $file_path})
MERGE (i:Import {module: $module})
MERGE (m)-[:IMPORTS]->(i)
"""

_MERGE_DECORATOR_ON_CLASS = """
MATCH (c:Class {name: $entity_name, file_path: $file_path})
MERGE (d:Decorator {name: $decorator_name})
MERGE (c)-[:DECORATED_BY]->(d)
"""

_MERGE_DECORATOR_ON_FUNCTION = """
MATCH (f:Function {name: $entity_name, file_path: $file_path})
MERGE (d:Decorator {name: $decorator_name})
MERGE (f)-[:DECORATED_BY]->(d)
"""

_MERGE_PARAMETER = """
MATCH (f:Function {name: $func_name, file_path: $file_path})
MERGE (p:Parameter {name: $param_name, owner_func: $func_name, owner_file: $file_path})
SET p.type_hint = $type_hint
MERGE (f)-[:HAS_PARAMETER]->(p)
"""

# CALLS relationships — written in a second pass after all nodes exist.
# Prefers same-file callee when multiple functions share a name.
_MERGE_CALLS_FROM_FUNCTION = """
MATCH (caller:Function {name: $caller_name, file_path: $file_path})
MATCH (callee) WHERE (callee:Function OR callee:Method) AND callee.name = $callee_name
WITH caller, callee
ORDER BY CASE WHEN callee.file_path = $file_path THEN 0 ELSE 1 END, id(callee)
LIMIT 1
MERGE (caller)-[:CALLS]->(callee)
"""

_MERGE_CALLS_FROM_METHOD = """
MATCH (caller:Method {name: $caller_name, file_path: $file_path, class_name: $class_name})
MATCH (callee) WHERE (callee:Function OR callee:Method) AND callee.name = $callee_name
WITH caller, callee
ORDER BY CASE WHEN callee.file_path = $file_path THEN 0 ELSE 1 END, id(callee)
LIMIT 1
MERGE (caller)-[:CALLS]->(callee)
"""


async def write_module(module: ParsedModule) -> None:
    """Persist a parsed module and all its entities to Neo4j."""
    logger.debug("writing_module", file=module.file_path)

    # Module node
    await run_write_query(
        _MERGE_MODULE,
        {"file_path": module.file_path, "name": module.name, "docstring": module.docstring},
    )

    # Imports
    for imp in module.imports:
        await run_write_query(_MERGE_IMPORT, {"file_path": module.file_path, "module": imp["module"]})

    # Top-level functions
    for func in module.functions:
        await _write_function(func, module.file_path)
        await run_write_query(
            _MERGE_MODULE_CONTAINS_FUNCTION,
            {"file_path": module.file_path, "func_name": func.name},
        )

    # Classes
    for cls in module.classes:
        await _write_class(cls, module.file_path)
        await run_write_query(
            _MERGE_MODULE_CONTAINS_CLASS,
            {"file_path": module.file_path, "class_name": cls.name},
        )

    logger.debug("module_written", file=module.file_path)


async def _write_function(func: ParsedFunction, file_path: str) -> None:
    """Persist a function node with its parameters and decorators."""
    await run_write_query(
        _MERGE_FUNCTION,
        {
            "name": func.name,
            "file_path": file_path,
            "line_number": func.line_number,
            "docstring": func.docstring,
            "is_async": func.is_async,
            "signature": func.signature[:500],  # truncate very long signatures
            "decorators": func.decorators,
        },
    )
    for param in func.parameters:
        await run_write_query(
            _MERGE_PARAMETER,
            {
                "func_name": func.name,
                "file_path": file_path,
                "param_name": param["name"],
                "type_hint": param["type_hint"],
            },
        )
    for dec in func.decorators:
        await run_write_query(
            _MERGE_DECORATOR_ON_FUNCTION,
            {"entity_name": func.name, "file_path": file_path, "decorator_name": dec},
        )


async def _write_class(cls: ParsedClass, file_path: str) -> None:
    """Persist a class node with its methods, decorators, and inheritance."""
    await run_write_query(
        _MERGE_CLASS,
        {
            "name": cls.name,
            "file_path": file_path,
            "line_number": cls.line_number,
            "docstring": cls.docstring,
            "decorators": cls.decorators,
        },
    )
    for dec in cls.decorators:
        await run_write_query(
            _MERGE_DECORATOR_ON_CLASS,
            {"entity_name": cls.name, "file_path": file_path, "decorator_name": dec},
        )
    for base in cls.base_classes:
        # Attempt to link known base classes; unknown ones get stubs
        await run_write_query(
            _MERGE_INHERITANCE,
            {
                "child_name": cls.name,
                "child_file": file_path,
                "parent_name": base,
                "parent_file": file_path,  # approximate; may be in a different file
            },
        )
    for method in cls.methods:
        await run_write_query(
            _MERGE_METHOD,
            {
                "name": method.name,
                "file_path": file_path,
                "class_name": cls.name,
                "line_number": method.line_number,
                "docstring": method.docstring,
                "is_async": method.is_async,
                "signature": method.signature[:500],
                "decorators": method.decorators,
            },
        )
        await run_write_query(
            _MERGE_CLASS_CONTAINS_METHOD,
            {"class_name": cls.name, "file_path": file_path, "method_name": method.name},
        )


async def write_calls(module: ParsedModule) -> int:
    """Write CALLS relationships for all functions and methods in a module.

    Must be called after all nodes are indexed so callees can be resolved.

    Args:
        module: The parsed module whose call edges should be written.

    Returns:
        Number of CALLS relationships successfully written.
    """
    written = 0

    for func in module.functions:
        for callee_name in func.calls:
            try:
                await run_write_query(
                    _MERGE_CALLS_FROM_FUNCTION,
                    {
                        "caller_name": func.name,
                        "file_path": module.file_path,
                        "callee_name": callee_name,
                    },
                )
                written += 1
            except Exception as exc:
                logger.debug(
                    "calls_edge_skipped",
                    caller=func.name,
                    callee=callee_name,
                    error=str(exc),
                )

    for cls in module.classes:
        for method in cls.methods:
            for callee_name in method.calls:
                try:
                    await run_write_query(
                        _MERGE_CALLS_FROM_METHOD,
                        {
                            "caller_name": method.name,
                            "file_path": module.file_path,
                            "class_name": cls.name,
                            "callee_name": callee_name,
                        },
                    )
                    written += 1
                except Exception as exc:
                    logger.debug(
                        "calls_edge_skipped",
                        caller=method.name,
                        callee=callee_name,
                        error=str(exc),
                    )

    return written
