"""Tests for the indexer MCP tools."""
import textwrap
import pytest

from indexer.tools.parse_ast import parse_python_ast
from indexer.tools.get_status import get_status


SAMPLE_CODE = textwrap.dedent("""
    class Foo:
        def bar(self): pass

    def baz(x: int) -> str:
        return str(x)
""")


def test_parse_python_ast_classes():
    result = parse_python_ast(SAMPLE_CODE)
    assert "classes" in result
    assert any(c["name"] == "Foo" for c in result["classes"])


def test_parse_python_ast_functions():
    result = parse_python_ast(SAMPLE_CODE)
    assert "functions" in result
    assert any(f["name"] == "baz" for f in result["functions"])


def test_parse_python_ast_bad_syntax():
    result = parse_python_ast("def broken(:")
    assert "error" in result


def test_get_status_no_jobs():
    result = get_status()
    assert "total" in result
    assert result["total"] >= 0


def test_get_status_missing_job():
    result = get_status("nonexistent-job-id")
    assert "error" in result
