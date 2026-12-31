"""Tests for the parser and AST."""
import pytest

from compiler import ast_nodes as ast
from compiler.lexer import Lexer
from compiler.parser import Parser


def parse(source):
    tokens, errors = Lexer(source).tokenize()
    assert errors == []
    return Parser(tokens, source).parse()


def show(node):
    """Compact prefix form of an expression."""
    if isinstance(node, ast.Binary):
        return f"({node.operator} {show(node.left)} {show(node.right)})"
    if isinstance(node, ast.Unary):
        return f"({node.operator} {show(node.operand)})"
    return str(getattr(node, "name", getattr(node, "value", "?")))


@pytest.mark.parametrize("source, expected", [
    ("1 + 2 * 3", "(+ 1 (* 2 3))"),
    ("(1 + 2) * 3", "(* (+ 1 2) 3)"),
    ("8 - 3 - 2", "(- (- 8 3) 2)"),
    ("2 ** 3 ** 2", "(** 2 (** 3 2))"),
    ("-2 ** 2", "(- (** 2 2))"),
    ("2 ** -1", "(** 2 (- 1))"),
    ("not a == b or c and d", "(or (not (== a b)) (and c d))"),
])
def test_precedence(source, expected):
    program, errors = parse(f"x = {source};")
    assert errors == []
    assert show(program.statements[0].value) == expected


def test_all_statements():
    program, errors = parse("""
        func add(int a, int b) -> int { return a + b; }
        func hi() { print("hi"); return; }
        int x = int(input("n: "));
        x = add(x, 1);
        hi();
        if (x > 0) { x = 0; } else if (x < 0) { x = 1; } else { }
        while (x < 3) { x = x + 1; }
        for (int i = 0; i < 3; i = i + 1) { if (true) { print(i); } }
    """)
    assert errors == []
    assert [type(s).__name__ for s in program.statements] == [
        "FunctionDecl", "FunctionDecl", "VarDecl", "Assign", "CallStmt",
        "If", "While", "For"]


@pytest.mark.parametrize("source, message", [
    ("int x = 5", "expected ';'"),
    ("int x;", "initial value"),
    ("x = (1 + 2;", "expected ')'"),
    ("x = ;", "expected an expression"),
    ("x = 1 < 2 < 3;", "chained"),
    ("if x > 1 { }", "expected '('"),
    ("while (true) { x = 1;", "expected '}'"),
    ("{ func f() { } }", "top level"),
    ("}", "expected a statement"),
    ("print();", "expected an expression"),
])
def test_syntax_errors(source, message):
    _, errors = parse(source)
    assert errors
    assert message in errors[0].message


def test_recovers_and_reports_several_errors():
    _, errors = parse("int a = 1\nint b = ;\nprint(a;\n")
    assert [e.line for e in errors] == [1, 2, 3]


@pytest.mark.parametrize("source", [
    "x = " + "(" * 5000 + "1" + ")" * 5000 + ";",
    "x = " + "1+" * 5000 + "1;",
])
def test_deep_nesting_does_not_crash(source):
    _, errors = parse(source)
    assert "too deeply" in errors[0].message


@pytest.mark.parametrize("source", [
    "{{{{", "))))", "func (", "for (;;) {}", "else { }", "x", "if (",
])
def test_garbage_terminates_with_errors(source):
    _, errors = parse(source)
    assert errors
