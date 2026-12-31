"""Tests for bugs found by stress testing, plus a wider random test."""
import random

from compiler.compiler_pipeline import compile_source, run_program
from compiler.optimizer import optimize
from tac_interpreter import run
from test_optimizer import build


def execute(source, stdin="", timeout=10):
    result = compile_source(source)
    assert result.errors == []
    return run_program(result.python_code, stdin, timeout)


def test_signed_zero_is_not_merged():
    source = ("float a = float(input()); float p = a * 0.0; "
              "float n = a * -0.0; print(p, n);")
    assert execute(source, "1").stdout == "0.0 -0.0\n"


def test_output_before_a_timeout_is_kept():
    result = execute("print(1); while (true) { }", timeout=2)
    assert result.exit_code is None and result.stdout == "1\n"


def test_output_flood_is_truncated():
    result = execute("while (true) { print(123456789); }", timeout=1)
    assert len(result.stdout) == 20_000


def test_memory_error_is_handled():
    code = compile_source("print(1);").python_code
    code = code.replace("print(1)", "raise MemoryError")
    result = run_program(code)
    assert result.stderr == "Runtime error: MemoryError\n"


def mixed_program(seed):
    """Floats, bools, strings, globals changed by calls, and/or."""
    rng = random.Random(seed)

    def number(depth=0):
        if depth > 2 or rng.random() < 0.35:
            return rng.choice(["x", "y", "g", "0.0", "-0.0", "1.0", "2",
                               "0", "1", "-1.5"])
        if rng.random() < 0.15:
            return f"f({number(depth + 1)})"
        op = rng.choice("+-*/%")
        return f"({number(depth + 1)} {op} {number(depth + 1)})"

    def boolean(depth=0):
        if depth > 1 or rng.random() < 0.3:
            return rng.choice(["true", "false", "p"])
        kind = rng.choice(["and", "or", "not", "<", "=="])
        if kind == "not":
            return f"(not {boolean(depth + 1)})"
        side = boolean if kind in ("and", "or") else number
        return f"({side(depth + 1)} {kind} {side(depth + 1)})"

    def statement(depth=0):
        choice = rng.randrange(7 if depth < 2 else 5)
        if choice <= 1:
            return f"{rng.choice('xyg')} = {number()};"
        if choice == 2:
            return f"p = {boolean()};"
        if choice == 3:
            return f"print({number()}, {boolean()}, {number()});"
        if choice == 4:
            return f's = s + string({number()}); print(s);'
        body = " ".join(statement(depth + 1) for _ in range(3))
        if choice == 5:
            return f"if ({boolean()}) {{ {body} }} else {{ {statement(2)} }}"
        counter = f"i{rng.randrange(10**9)}"
        return (f"for (int {counter} = 0; {counter} < 2; "
                f"{counter} = {counter} + 1) {{ {body} }}")

    return " ".join(statement() for _ in range(8))


def test_mixed_type_random_programs():
    header = ("float g = 1; func f(float n) -> float "
              "{ g = g + 1; return n - g; } float x = 2; float y = -0.0; "
              'bool p = true; string s = "";')
    for seed in range(1000):
        body = mixed_program(seed)
        program = build(f"{header} {body} print(x, y, g, p, s);")
        assert run(optimize(program)) == run(program), f"seed {seed}"
