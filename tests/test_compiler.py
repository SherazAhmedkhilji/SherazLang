"""End-to-end tests: compile to Python and run it in a new process."""
import subprocess
import sys
from pathlib import Path

import pytest

from compiler.code_generator import CodeGenerator
from compiler.optimizer import optimize
from tac_interpreter import run
from test_optimizer import build, random_program

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def execute(program, folder, stdin=""):
    path = folder / "program.py"
    path.write_text(CodeGenerator().generate(program), encoding="utf-8")
    return subprocess.run([sys.executable, str(path)], input=stdin,
                          capture_output=True, text=True, timeout=20)


def both(source, folder, stdin=""):
    """Run unoptimized and optimized builds; they must agree."""
    plain = execute(build(source), folder, stdin)
    fast = execute(optimize(build(source)), folder, stdin)
    assert (plain.stdout, plain.returncode) == (
        fast.stdout, fast.returncode), plain.stderr + fast.stderr
    return fast


@pytest.mark.parametrize("name, stdin, expected", [
    ("hello", "", "Hello Sheraz\n"),
    ("precedence", "", "14\n"),
    ("functions", "", "1\n4\n9\n16\n25\n"),
    ("factorial", "", "120\n"),
    ("optimize", "3\n", "n: 23 23\n"),
])
def test_examples(tmp_path, name, stdin, expected):
    source = (EXAMPLES / f"{name}.sl").read_text(encoding="utf-8")
    result = both(source, tmp_path, stdin)
    assert (result.stdout, result.returncode) == (expected, 0)


@pytest.mark.parametrize("source, expected", [
    ("print(true, 1 < 0, string(false) + \"!\");", "true false false!\n"),
    ("float x = 3; print(x, 7 / 2, 7 % 3, 2 ** 3);", "3.0 3.5 1 8\n"),
    ("int a = -2; int b = int(\"2\"); print(a ** b, -2 ** 2);", "4 -4\n"),
    ("int x = 1; int x_1 = 2; { int x = 3; print(x, x_1); } print(x);",
     "3 2\n1\n"),
    ("int str = 1; int None = 2; print(str + None);", "3\n"),
    ("int g = 0; func f() { g = g + 1; } f(); f(); print(g);", "2\n"),
    ("int i = 0; while (i < 6) { if (i % 2 == 0) { print(i); } "
     "i = i + 1; }", "0\n2\n4\n"),
    ('print("a\\tb \\"q\\"");', 'a\tb "q"\n'),
])
def test_programs(tmp_path, source, expected):
    result = both(source, tmp_path)
    assert (result.stdout, result.returncode) == (expected, 0)


@pytest.mark.parametrize("source", [
    "print(1 / 0);",
    "int b = -1; print(2 ** b);",
    "float b = -8; print(b ** 0.5);",
    'print(int("abc"));',
    "func f() { f(); } f();",
    "print(input());",
])
def test_runtime_errors_are_reported(tmp_path, source):
    result = both(source, tmp_path)
    assert result.returncode == 1
    assert result.stderr.startswith("Runtime error:")
    assert "Traceback" not in result.stderr


def test_random_programs_match_the_tac(tmp_path):
    for seed in range(60):
        program = build(random_program(seed))
        lines = run(program)
        failed = bool(lines) and lines[-1].startswith("error:")
        expected = "".join(
            f"{line}\n" for line in (lines[:-1] if failed else lines))
        result = execute(optimize(program), tmp_path)
        assert (result.stdout, result.returncode) == (
            expected, int(failed)), f"seed {seed}"
