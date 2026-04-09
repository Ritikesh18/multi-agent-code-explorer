"""Async Neo4j driver factory — shared singleton pattern."""
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession

from shared.logging import get_logger

logger = get_logger(__name__)

_driver: AsyncDriver | None = None


async def init_driver(uri: str, user: str, password: str) -> AsyncDriver:
    """Initialise the global async Neo4j driver."""
    global _driver
    _driver = AsyncGraphDatabase.driver(uri, auth=(user, password))
    # Verify connectivity
    await _driver.verify_connectivity()
    logger.info("neo4j_connected", uri=uri)
    return _driver


async def close_driver() -> None:
    """Close the global async Neo4j driver."""
    global _driver
    if _driver:
        await _driver.close()
        _driver = None
        logger.info("neo4j_disconnected")


def get_driver() -> AsyncDriver:
    """Return the global driver; raises if not initialised."""
    if _driver is None:
        raise RuntimeError("Neo4j driver not initialised. Call init_driver() first.")
    return _driver


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Context manager yielding a Neo4j session from the global driver."""
    driver = get_driver()
    async with driver.session() as session:
        yield session


async def run_query(
    query: str, parameters: dict | None = None
) -> list[dict]:
    """Execute a read query and return results as a list of dicts."""
    async with get_session() as session:
        result = await session.run(query, parameters or {})
        records = await result.data()
        return records


async def run_write_query(
    query: str, parameters: dict | None = None
) -> list[dict]:
    """Execute a write query inside a transaction."""
    async with get_session() as session:
        result = await session.run(query, parameters or {})
        records = await result.data()
        return records


SCHEMA_QUERIES = [
    # Node uniqueness constraints
    "CREATE CONSTRAINT module_path IF NOT EXISTS FOR (m:Module) REQUIRE m.file_path IS UNIQUE",
    "CREATE CONSTRAINT class_unique IF NOT EXISTS FOR (c:Class) REQUIRE (c.name, c.file_path) IS NODE KEY",
    "CREATE CONSTRAINT function_unique IF NOT EXISTS FOR (f:Function) REQUIRE (f.name, f.file_path) IS NODE KEY",
    # Indexes for fast lookup
    "CREATE INDEX class_name IF NOT EXISTS FOR (c:Class) ON (c.name)",
    "CREATE INDEX function_name IF NOT EXISTS FOR (f:Function) ON (f.name)",
    "CREATE INDEX module_name IF NOT EXISTS FOR (m:Module) ON (m.name)",
]


async def ensure_schema() -> None:
    """Create Neo4j schema constraints and indexes idempotently."""
    for query in SCHEMA_QUERIES:
        try:
            await run_write_query(query)
        except Exception as exc:
            # Some constraints may already exist on restart
            logger.warning("schema_query_skipped", query=query[:60], error=str(exc))
    logger.info("neo4j_schema_ready")
