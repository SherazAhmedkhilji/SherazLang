"""Check the documented output of the example programs."""
from pathlib import Path

import pytest

from compiler.compiler_pipeline import compile_source, run_program

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.mark.parametrize("name, expected", [
    ("arithmetic", "22 12 85\n3.4 2 25\n"),
    ("conditions", "B\n"),
    ("loops", "Sum: 55\n3\n2\n1\n"),
])
def test_example_output(name, expected):
    source = (EXAMPLES / f"{name}.sl").read_text(encoding="utf-8")
    result = compile_source(source)
    assert result.errors == []
    assert run_program(result.python_code).stdout == expected
