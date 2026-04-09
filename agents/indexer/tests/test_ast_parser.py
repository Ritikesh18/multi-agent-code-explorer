"""Tests for the AST parser service."""
import textwrap
import tempfile
import os
import pytest

from indexer.services.ast_parser import parse_file, ParsedModule, ParsedClass, ParsedFunction


SAMPLE_CODE = textwrap.dedent("""
    '''Module docstring.'''
    import os
    from typing import Optional

    class MyClass(BaseModel):
        '''A sample class.'''

        def __init__(self, name: str, value: int = 0):
            self.name = name

        @property
        def upper_name(self) -> str:
            return self.name.upper()

    async def my_async_func(x: int, y: Optional[str] = None) -> dict:
        '''Async function.'''
        return {"x": x, "y": y}

    def plain_func(a, b):
        return a + b
""")


@pytest.fixture
def sample_file(tmp_path):
    f = tmp_path / "sample.py"
    f.write_text(SAMPLE_CODE)
    return str(f)


def test_parse_file_returns_module(sample_file):
    result = parse_file(sample_file)
    assert result is not None
    assert isinstance(result, ParsedModule)


def test_parse_module_docstring(sample_file):
    result = parse_file(sample_file)
    assert result.docstring == "Module docstring."


def test_parse_imports(sample_file):
    result = parse_file(sample_file)
    import_modules = [i["module"] for i in result.imports]
    assert "os" in import_modules
    assert any("Optional" in m for m in import_modules)


def test_parse_class(sample_file):
    result = parse_file(sample_file)
    assert len(result.classes) == 1
    cls = result.classes[0]
    assert isinstance(cls, ParsedClass)
    assert cls.name == "MyClass"
    assert "BaseModel" in cls.base_classes
    assert cls.docstring == "A sample class."


def test_parse_class_methods(sample_file):
    result = parse_file(sample_file)
    cls = result.classes[0]
    method_names = [m.name for m in cls.methods]
    assert "__init__" in method_names
    assert "upper_name" in method_names


def test_parse_method_decorator(sample_file):
    result = parse_file(sample_file)
    cls = result.classes[0]
    upper_name = next(m for m in cls.methods if m.name == "upper_name")
    assert "property" in upper_name.decorators


def test_parse_async_function(sample_file):
    result = parse_file(sample_file)
    async_funcs = [f for f in result.functions if f.is_async]
    assert len(async_funcs) == 1
    assert async_funcs[0].name == "my_async_func"


def test_parse_function_parameters(sample_file):
    result = parse_file(sample_file)
    func = next(f for f in result.functions if f.name == "my_async_func")
    param_names = [p["name"] for p in func.parameters]
    assert "x" in param_names
    assert "y" in param_names


def test_parse_function_docstring(sample_file):
    result = parse_file(sample_file)
    func = next(f for f in result.functions if f.name == "my_async_func")
    assert func.docstring == "Async function."


def test_parse_invalid_syntax(tmp_path):
    bad_file = tmp_path / "bad.py"
    bad_file.write_text("def broken(: syntax error")
    result = parse_file(str(bad_file))
    assert result is None


def test_parse_nonexistent_file():
    result = parse_file("/nonexistent/path/file.py")
    assert result is None


def test_parse_module_name(sample_file):
    result = parse_file(sample_file)
    assert result.name == "sample"
