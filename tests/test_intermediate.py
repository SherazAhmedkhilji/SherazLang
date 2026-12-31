"""Tests for three-address code generation."""
from compiler.intermediate_code import IRGenerator
from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic_analyzer import SemanticAnalyzer


def tac(source):
    tokens, errors = Lexer(source).tokenize()
    assert errors == []
    tree, errors = Parser(tokens, source).parse()
    assert errors == []
    _, errors = SemanticAnalyzer(source).analyze(tree)
    assert errors == []
    lines = IRGenerator().generate(tree).format().split("\n")
    return [line.strip() for line in lines]


def main_code(source):
    lines = tac(source)
    return lines[lines.index("main:") + 1:]


def test_arithmetic():
    assert main_code("int x = 2 + 3 * 4;") == [
        "$t1 = 3 * 4", "$t2 = 2 + $t1", "x = $t2"]


def test_widening_is_explicit():
    assert main_code("float a = 1; int b = 2; float c = b;") == [
        "a = 1.0", "b = 2", "$t1 = float(b)", "c = $t1"]


def test_if_else():
    assert main_code("if (true) { print(1); } else { print(2); }") == [
        "ifFalse true goto L1", "print 1", "goto L2", "L1:", "print 2",
        "L2:"]


def test_for_loop():
    assert main_code("for (int i = 0; i < 3; i = i + 1) { }") == [
        "i = 0", "L1:", "$t1 = i < 3", "ifFalse $t1 goto L2",
        "$t2 = i + 1", "i = $t2", "goto L1", "L2:"]


def test_short_circuit():
    assert main_code("bool a = false or true;") == [
        "$t1 = false", "if $t1 goto L1", "$t1 = true", "L1:", "a = $t1"]


def test_nested_calls_keep_params_together():
    code = main_code("func f(int a, int b) -> int { return a; } "
                     "print(f(1, f(2, 3)));")
    assert code == [
        "param 2", "param 3", "$t1 = call f, 2", "param 1", "param $t1",
        "$t2 = call f, 2", "print $t2"]


def test_global_is_saved_before_a_call():
    code = main_code("int x = 1; func f() -> int { x = 5; return 1; } "
                     "print(x + f());")
    assert code[1:3] == ["$t1 = x", "$t2 = call f, 0"]


def test_shadowed_names_stay_distinct():
    assert "x@1 = $t1" in main_code("int x = 1; { int x = x + 1; }")


def test_void_function_gets_return():
    assert tac("func f() { }")[:2] == ["func f():", "return"]
