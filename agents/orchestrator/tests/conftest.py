"""Test configuration for the orchestrator agent."""
import os
import pytest

# Set required env vars before importing orchestrator modules
os.environ.setdefault("GROQ_API_KEY", "test-key-not-real")
os.environ.setdefault("NEO4J_URI", "bolt://localhost:7687")
os.environ.setdefault("NEO4J_USER", "neo4j")
os.environ.setdefault("NEO4J_PASSWORD", "password")
