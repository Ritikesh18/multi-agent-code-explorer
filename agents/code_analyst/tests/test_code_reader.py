"""Tests for the code reader service."""
import textwrap
import pytest

from code_analyst.services.code_reader import (
    extract_function_source,
    extract_class_source,
    get_snippet_with_context,
    read_file,
)


SAMPLE_CODE = textwrap.dedent("""\
    class Calculator:
        '''A simple calculator.'''

        def add(self, a: int, b: int) -> int:
            '''Add two numbers.'''
            return a + b

        def subtract(self, a: int, b: int) -> int:
            return a - b

    def standalone(x: float) -> float:
        return x * 2.0
""")


@pytest.fixture
def sample_file(tmp_path):
    f = tmp_path / "calculator.py"
    f.write_text(SAMPLE_CODE)
    return str(f)


def test_read_file(sample_file):
    content = read_file(sample_file)
    assert "Calculator" in content
    assert "standalone" in content


def test_read_file_not_found():
    from shared.exceptions import ToolExecutionError
    with pytest.raises(ToolExecutionError):
        read_file("/nonexistent/file.py")


def test_extract_function_source(sample_file):
    source = extract_function_source(sample_file, "standalone")
    assert source is not None
    assert "standalone" in source
    assert "x * 2.0" in source


def test_extract_function_not_found(sample_file):
    result = extract_function_source(sample_file, "nonexistent_func")
    assert result is None


def test_extract_class_source(sample_file):
    source = extract_class_source(sample_file, "Calculator")
    assert source is not None
    assert "Calculator" in source
    assert "add" in source


def test_extract_class_not_found(sample_file):
    result = extract_class_source(sample_file, "NonExistentClass")
    assert result is None


def test_get_snippet_with_context(sample_file):
    snippet = get_snippet_with_context(sample_file, 4, context_lines=2)
    assert "4" in snippet  # line number should appear
    assert "|" in snippet  # separator present


def test_extract_method_source(sample_file):
    # Methods are also FunctionDef nodes, should be extractable
    source = extract_function_source(sample_file, "add")
    assert source is not None
    assert "return a + b" in source
