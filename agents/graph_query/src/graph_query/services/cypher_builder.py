"""Cypher query templates for the Graph Query Agent."""

FIND_ENTITY_BY_NAME = """
MATCH (n)
WHERE (n:Class OR n:Function OR n:Method OR n:Module)
  AND toLower(n.name) CONTAINS toLower($name)
RETURN labels(n)[0] AS type, n.name AS name, n.file_path AS file_path,
       n.line_number AS line_number, n.docstring AS docstring
LIMIT $limit
"""

GET_CLASS_DETAILS = """
MATCH (c:Class {name: $name})
OPTIONAL MATCH (c)-[:CONTAINS]->(m:Method)
OPTIONAL MATCH (c)-[:INHERITS_FROM]->(parent:Class)
OPTIONAL MATCH (c)-[:DECORATED_BY]->(d:Decorator)
RETURN c.name AS name, c.file_path AS file_path,
       c.docstring AS docstring, c.line_number AS line_number,
       collect(DISTINCT m.name) AS methods,
       collect(DISTINCT parent.name) AS parents,
       collect(DISTINCT d.name) AS decorators
"""

GET_FUNCTION_DETAILS = """
MATCH (f)
WHERE (f:Function OR f:Method) AND f.name = $name
OPTIONAL MATCH (f)-[:HAS_PARAMETER]->(p:Parameter)
OPTIONAL MATCH (f)-[:DECORATED_BY]->(d:Decorator)
RETURN f.name AS name, f.file_path AS file_path, labels(f)[0] AS type,
       f.is_async AS is_async, f.docstring AS docstring,
       f.line_number AS line_number, f.signature AS signature,
       collect(DISTINCT {name: p.name, type_hint: p.type_hint}) AS parameters,
       collect(DISTINCT d.name) AS decorators
"""

GET_DEPENDENCIES = """
MATCH (source)
WHERE (source:Class OR source:Function OR source:Method) AND source.name = $name
OPTIONAL MATCH (source)<-[:CONTAINS]-(module:Module)-[:IMPORTS]->(imp:Import)
OPTIONAL MATCH (source)-[:INHERITS_FROM]->(parent)
RETURN source.name AS entity,
       collect(DISTINCT imp.module) AS imports,
       collect(DISTINCT parent.name) AS inherits_from
"""

GET_DEPENDENTS = """
MATCH (target)
WHERE (target:Class OR target:Function) AND target.name = $name
OPTIONAL MATCH (dependent)-[:INHERITS_FROM]->(target)
OPTIONAL MATCH (module:Module)-[:IMPORTS]->(i:Import)
WHERE i.module CONTAINS target.name
RETURN target.name AS entity,
       collect(DISTINCT dependent.name) AS inherited_by,
       collect(DISTINCT module.name) AS imported_by
LIMIT $limit
"""

TRACE_IMPORTS = """
MATCH (m:Module {name: $module_name})-[:IMPORTS]->(i:Import)
RETURN m.name AS module, m.file_path AS file_path,
       collect(i.module) AS imports
"""

FIND_RELATED = """
MATCH (source)
WHERE (source:Class OR source:Function OR source:Module) AND source.name = $name
MATCH (source)-[r]->(related)
WHERE type(r) = $relationship_type
RETURN source.name AS source, type(r) AS relationship,
       related.name AS related_name, labels(related)[0] AS related_type
LIMIT $limit
"""

GRAPH_STATISTICS = """
MATCH (n)
RETURN labels(n)[0] AS node_type, count(n) AS count
ORDER BY count DESC
"""

RELATIONSHIP_STATISTICS = """
MATCH ()-[r]->()
RETURN type(r) AS relationship_type, count(r) AS count
ORDER BY count DESC
"""

GET_ALL_CLASSES = """
MATCH (c:Class)
OPTIONAL MATCH (c)-[:INHERITS_FROM]->(parent:Class)
RETURN c.name AS name, c.file_path AS file_path,
       collect(DISTINCT parent.name) AS parents
ORDER BY c.name
LIMIT $limit
"""

GET_CLASSES_WITH_DECORATOR = """
MATCH (c:Class)-[:DECORATED_BY]->(d:Decorator {name: $decorator_name})
RETURN c.name AS name, c.file_path AS file_path, c.docstring AS docstring
ORDER BY c.name
"""

GET_FUNCTIONS_WITH_DECORATOR = """
MATCH (f:Function)-[:DECORATED_BY]->(d:Decorator {name: $decorator_name})
RETURN f.name AS name, f.file_path AS file_path, f.docstring AS docstring
ORDER BY f.name
"""

FIND_SUBCLASSES = """
MATCH (child:Class)-[:INHERITS_FROM*1..3]->(parent:Class {name: $parent_name})
RETURN child.name AS name, child.file_path AS file_path
ORDER BY child.name
"""
