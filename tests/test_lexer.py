"""Tests for the lexical analyzer."""
import pytest

from compiler.lexer import Lexer
from compiler.tokens import TokenType as T


def lex(source):
    return Lexer(source).tokenize()


def kinds(source):
    tokens, errors = lex(source)
    assert errors == []
    return [token.type for token in tokens]


def test_declaration():
    assert kinds("int x = 10;") == [
        T.INT, T.IDENTIFIER, T.ASSIGN, T.INT_LITERAL, T.SEMICOLON, T.EOF]


def test_two_character_operators():
    assert kinds("** == != <= >= ->")[:-1] == [
        T.POWER, T.EQUAL, T.NOT_EQUAL, T.LESS_EQUAL, T.GREATER_EQUAL,
        T.ARROW]


def test_literal_values():
    tokens, errors = lex('7 3.5 true "a\\nb"')
    assert errors == []
    assert [t.value for t in tokens[:-1]] == [7, 3.5, True, "a\nb"]


def test_keyword_prefix_is_identifier():
    assert kinds("iff intx _if")[:-1] == [T.IDENTIFIER] * 3


def test_comments_and_positions():
    tokens, errors = lex("// one\n/* two\nthree */ x\r\n  y")
    assert errors == []
    assert [(t.line, t.column) for t in tokens[:-1]] == [(3, 10), (4, 3)]


@pytest.mark.parametrize("source, message", [
    ("@", "invalid character"),
    ("!", "invalid character"),
    ("12abc", "malformed number"),
    ("1.2.3", "malformed number"),
    ("5.", "malformed number"),
    (".5", "malformed number"),
    ('"open', "unterminated string"),
    ('"bad\\q"', "unknown escape"),
    ("/* open", "unterminated block comment"),
    ("9" * 400 + ".0", "too large"),
])
def test_errors(source, message):
    _, errors = lex(source)
    assert len(errors) == 1
    assert message in errors[0].message


def test_reports_all_errors_with_positions():
    _, errors = lex("@\n  $")
    assert [(e.line, e.column) for e in errors] == [(1, 1), (2, 3)]


def test_empty_source():
    assert kinds("") == [T.EOF]
