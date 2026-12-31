"""Tests for semantic analysis."""
import pytest

from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic_analyzer import SemanticAnalyzer


def analyze(source):
    tokens, errors = Lexer(source).tokenize()
    assert errors == []
    program, errors = Parser(tokens, source).parse()
    assert errors == []
    return SemanticAnalyzer(source).analyze(program)


@pytest.mark.parametrize("source", [
    "float x = 1; x = x + 2;",
    "int x = 1; { int x = x + 1; print(x); }",
    'string s = "a" + "b"; bool b = s < "c";',
    'int n = int(input("n: "));',
    "func f(int n) -> int { if (n < 1) { return 0; } "
    "return f(n - 1); } print(f(3));",
    "func f(int n) -> int { if (n > 0) { return 1; } "
    "else { return 0; } }",
    "for (int i = 0; i < 3; i = i + 1) { } int i = 0;",
])
def test_valid(source):
    _, errors = analyze(source)
    assert errors == []


@pytest.mark.parametrize("source, message", [
    ("print(x);", "not declared"),
    ("int x = x;", "not declared"),
    ("{ int y = 1; } print(y);", "not declared"),
    ("int x = 1; int x = 2;", "already declared"),
    ("func f(int a, int a) { }", "already declared"),
    ("func f(int a) { int a = 1; }", "already declared"),
    ('int x = "hi";', "needs int, got string"),
    ("int x = 4 / 2;", "needs int, got float"),
    ('string s = "a" + 1;', "cannot combine"),
    ("if (1) { }", "needs bool"),
    ("bool b = not 1;", "cannot be used on int"),
    ("f(); func f() { }", "not declared"),
    ("func f(int a) { } f();", "takes 1 argument"),
    ('func f(int a) { } f("x");', "argument 1"),
    ("func f() { } int x = f();", "returns no value"),
    ("int x = 1; x();", "not a function"),
    ("func f() { } f = 1;", "cannot assign to function"),
    ("return 1;", "outside a function"),
    ("func f() { return 1; }", "returns no value"),
    ("func f() -> int { return; }", "must return int"),
    ("func f() -> int { while (true) { return 1; } }", "every path"),
    ('bool b = bool("no");', "cannot convert"),
])
def test_invalid(source, message):
    _, errors = analyze(source)
    assert len(errors) == 1
    assert message in errors[0].message


def test_symbol_table_keeps_scopes():
    table, _ = analyze("int x = 1; { int x = 2; }")
    assert [s.unique_name for s in table.all_symbols] == ["x", "x@1"]


def test_suggests_similar_name():
    _, errors = analyze("int count = 1; print(cont);")
    assert "count" in errors[0].suggestion
