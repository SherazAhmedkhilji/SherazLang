"""The optimizer must shrink code without changing behaviour."""
import random

import pytest

from compiler.intermediate_code import IRGenerator
from compiler.lexer import Lexer
from compiler.optimizer import optimize
from compiler.parser import Parser
from compiler.semantic_analyzer import SemanticAnalyzer
from tac_interpreter import run


def build(source):
    tokens, errors = Lexer(source).tokenize()
    assert errors == []
    tree, errors = Parser(tokens, source).parse()
    assert errors == []
    _, errors = SemanticAnalyzer(source).analyze(tree)
    assert errors == []
    return IRGenerator().generate(tree)


def optimized(source):
    lines = optimize(build(source)).format().split("\n")
    return [line.strip() for line in lines]


@pytest.mark.parametrize("source, expected", [
    ("int x = 2 + 3 * 4; print(x);", ["main:", "print 14"]),
    ("if (1 > 2) { print(1); } print(2);", ["main:", "print 2"]),
    ("while (false) { print(1); }", ["main:"]),
    ('int n = int(input()); print(n * 1 + 0);',
     ["main:", "$t1 = input", "$t2 = int($t1)", "print $t2"]),
])
def test_optimizations(source, expected):
    assert optimized(source) == expected


def test_common_subexpression():
    code = optimized("int a = int(input()); int b = a * a; "
                     "int c = a * a; print(b, c);")
    assert sum(" * " in line for line in code) == 1


def test_division_by_zero_is_kept():
    assert any("/ 0" in line for line in optimized("float x = 1 / 0;"))


@pytest.mark.parametrize("source", [
    "int x = 1; func f() { x = 2; } f(); print(x);",
    "int x = 1; func f() { print(x); } f(); x = 2; f();",
    "int i = 0; int s = 0; while (i < 5) { s = s + i; i = i + 1; } "
    "print(s);",
    "int a = 1; if (int(input()) > 0) { a = 2; } print(a);",
    "bool b = false and 1 / 0 > 0; print(b, true or false);",
    "float z = -0.0; print(z + 0, z * 1, z - 0);",
    "int a = 2; int b = -1; print(1); int c = a ** b;",
    "int u = 1 % 0; print(2);",
    'print(int("abc"));',
    "func f(int n) -> int { if (n <= 1) { return 1; } "
    "return n * f(n - 1); } int x = 2 + 3; print(f(x));",
    "int x = 3; { int x = x + 1; print(x); } print(x);",
])
def test_behaviour_is_preserved(source):
    program = build(source)
    assert run(optimize(program), ["5"]) == run(program, ["5"])


def random_program(seed):
    rng = random.Random(seed)
    names = ["a", "b", "c"]

    def value(depth=0):
        if depth > 1 or rng.random() < 0.4:
            return rng.choice(names + ["0", "1", "2", "g"])
        op = rng.choice(["+", "-", "*", "/int", "%", "f"])
        if op == "f":
            return f"f({value(depth + 1)})"
        if op == "/int":
            return f"int({value(depth + 1)} / {value(depth + 1)})"
        return f"({value(depth + 1)} {op} {value(depth + 1)})"

    def statement(depth=0):
        choice = rng.randrange(5 if depth < 2 else 3)
        if choice <= 1:
            return f"{rng.choice(names + ['g'])} = {value()};"
        if choice == 2:
            return f"print({value()}, {value()});"
        test = f"{value()} < {value()}"
        body = " ".join(statement(depth + 1) for _ in range(3))
        if choice == 3:
            return f"if ({test}) {{ {body} }} else {{ {statement(2)} }}"
        counter = f"i{rng.randrange(10**9)}"
        return (f"for (int {counter} = 0; {counter} < 3; "
                f"{counter} = {counter} + 1) {{ {body} }}")

    body = " ".join(statement() for _ in range(8))
    return ("int g = 1; func f(int n) -> int { g = g + 1; "
            "return n % 7 + g; } int a = 1; int b = 2; int c = 0; "
            f"{body} print(a, b, c, g);")


def test_random_programs():
    for seed in range(500):
        program = build(random_program(seed))
        assert run(optimize(program)) == run(program), f"seed {seed}"
