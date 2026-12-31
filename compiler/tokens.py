"""Token definitions shared by the lexer and the parser."""
from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    """Every kind of token in SherazLang."""

    # Literals and names
    INT_LITERAL = auto()
    FLOAT_LITERAL = auto()
    STRING_LITERAL = auto()
    IDENTIFIER = auto()

    # Keywords
    FUNC = auto()
    INT = auto()
    FLOAT = auto()
    STRING = auto()
    BOOL = auto()
    TRUE = auto()
    FALSE = auto()
    IF = auto()
    ELSE = auto()
    WHILE = auto()
    FOR = auto()
    RETURN = auto()
    PRINT = auto()
    INPUT = auto()
    AND = auto()
    OR = auto()
    NOT = auto()

    # Operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    POWER = auto()
    EQUAL = auto()
    NOT_EQUAL = auto()
    LESS = auto()
    GREATER = auto()
    LESS_EQUAL = auto()
    GREATER_EQUAL = auto()
    ASSIGN = auto()
    ARROW = auto()

    # Delimiters
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    COMMA = auto()
    SEMICOLON = auto()

    EOF = auto()


KEYWORDS: dict[str, TokenType] = {
    kind.name.lower(): kind
    for kind in (
        TokenType.FUNC, TokenType.INT, TokenType.FLOAT, TokenType.STRING,
        TokenType.BOOL, TokenType.TRUE, TokenType.FALSE, TokenType.IF,
        TokenType.ELSE, TokenType.WHILE, TokenType.FOR, TokenType.RETURN,
        TokenType.PRINT, TokenType.INPUT, TokenType.AND, TokenType.OR,
        TokenType.NOT,
    )
}

TWO_CHAR_TOKENS: dict[str, TokenType] = {
    "**": TokenType.POWER,
    "==": TokenType.EQUAL,
    "!=": TokenType.NOT_EQUAL,
    "<=": TokenType.LESS_EQUAL,
    ">=": TokenType.GREATER_EQUAL,
    "->": TokenType.ARROW,
}

ONE_CHAR_TOKENS: dict[str, TokenType] = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "%": TokenType.PERCENT,
    "<": TokenType.LESS,
    ">": TokenType.GREATER,
    "=": TokenType.ASSIGN,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    ",": TokenType.COMMA,
    ";": TokenType.SEMICOLON,
}


@dataclass(frozen=True)
class Token:
    """One token: its type, source text, value and position."""

    type: TokenType
    lexeme: str
    value: int | float | str | bool | None
    line: int
    column: int
