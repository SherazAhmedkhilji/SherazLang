"""Tests for the pipeline and the command line."""
import subprocess
import sys
from pathlib import Path

import pytest

from compiler.compiler_pipeline import compile_source, run_program

ROOT = Path(__file__).resolve().parent.parent


def test_success_fills_every_stage():
    result = compile_source("print(1);")
    assert result.ok and result.errors == []
    assert all((result.tokens, result.tree, result.symbols, result.ir,
                result.optimized))


@pytest.mark.parametrize("source, category", [
    ("@", "Lexical"), ("int x = ;", "Syntax"), ("x = 1;", "Semantic"),
])
def test_stops_at_the_failing_phase(source, category):
    result = compile_source(source)
    assert not result.ok
    assert result.errors[0].category == category


def test_large_program_compiles_and_runs():
    source = "int n = int(input());\n" + "if (n > 0) { print(n); }\n" * 1000
    result = compile_source(source)
    assert result.errors == []
    assert run_program(result.python_code, "1\n", 30).stdout == "1\n" * 1000


def test_infinite_loop_is_stopped():
    result = compile_source("while (true) { }")
    assert run_program(result.python_code, timeout=1).exit_code is None


def test_unicode_output():
    result = compile_source('print("سلام");')
    assert run_program(result.python_code).stdout == "سلام\n"


def cli(*arguments, folder):
    return subprocess.run(
        [sys.executable, str(ROOT / "main.py"), *arguments],
        capture_output=True, text=True, cwd=folder, timeout=20)


def test_cli(tmp_path):
    example = str(ROOT / "examples" / "factorial.sl")
    assert cli(example, "--run", folder=tmp_path).stdout == "120\n"
    assert (tmp_path / "output" / "factorial.py").exists()
    assert "call factorial" in cli(example, "--ir", folder=tmp_path).stdout
    bad = cli(str(ROOT / "examples" / "semantic_errors.sl"),
              folder=tmp_path)
    assert bad.returncode == 1 and "Semantic error" in bad.stderr
    assert cli("missing.sl", folder=tmp_path).returncode == 2
