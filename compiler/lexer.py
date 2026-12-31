"""Hand-written lexical analyzer: source text in, tokens out."""
import math
import string

from .error_handler import CompilerError
from .tokens import (KEYWORDS, ONE_CHAR_TOKENS, TWO_CHAR_TOKENS, Token,
                     TokenType)

DIGITS = frozenset(string.digits)
NAME_START = frozenset(string.ascii_letters + "_")
NAME_CHARS = NAME_START | DIGITS
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


class Lexer:
    """Scan the source one character at a time.

    After an error the lexer records it and carries on, so one run can
    report several problems.
    """

    def __init__(self, source: str) -> None:
        self.source = source.replace("\r\n", "\n")
        self.lines = self.source.split("\n")
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: list[Token] = []
        self.errors: list[CompilerError] = []

    def tokenize(self) -> tuple[list[Token], list[CompilerError]]:
        """Return all tokens (ending with EOF) and all errors."""
        while self._peek():
            char = self._peek()
            if char in " \t\r\n":
                self._advance()
            elif char == "/" and self._peek(1) == "/":
                self._skip_line_comment()
            elif char == "/" and self._peek(1) == "*":
                self._skip_block_comment()
            elif char in NAME_START:
                self._read_name()
            elif char in DIGITS or (char == "." and self._peek(1) in DIGITS):
                self._read_number()
            elif char == '"':
                self._read_string()
            else:
                self._read_symbol()
        self.tokens.append(
            Token(TokenType.EOF, "", None, self.line, self.column))
        return self.tokens, self.errors

    # ----- cursor helpers -----

    def _peek(self, offset: int = 0) -> str:
        """Look ahead without consuming; '' means end of input."""
        index = self.pos + offset
        return self.source[index] if index < len(self.source) else ""

    def _advance(self) -> str:
        """Consume one character and update the line and column."""
        char = self.source[self.pos]
        self.pos += 1
        if char == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return char

    def _error(self, message: str, line: int, column: int,
               suggestion: str) -> None:
        self.errors.append(CompilerError(
            "Lexical", message, line, column,
            self.lines[line - 1], suggestion))

    def _add(self, kind: TokenType, start: int, line: int, column: int,
             value: int | float | str | bool | None = None) -> None:
        lexeme = self.source[start:self.pos]
        self.tokens.append(Token(kind, lexeme, value, line, column))

    # ----- scanners -----

    def _skip_line_comment(self) -> None:
        while self._peek() not in ("", "\n"):
            self._advance()

    def _skip_block_comment(self) -> None:
        line, column = self.line, self.column
        self._advance()
        self._advance()
        while self._peek():
            if self._peek() == "*" and self._peek(1) == "/":
                self._advance()
                self._advance()
                return
            self._advance()
        self._error("unterminated block comment", line, column,
                    "close the comment with */")

    def _read_name(self) -> None:
        start, line, column = self.pos, self.line, self.column
        while self._peek() in NAME_CHARS:
            self._advance()
        text = self.source[start:self.pos]
        kind = KEYWORDS.get(text, TokenType.IDENTIFIER)
        if kind is TokenType.IDENTIFIER:
            value = text
        elif kind in (TokenType.TRUE, TokenType.FALSE):
            value = kind is TokenType.TRUE
        else:
            value = None
        self._add(kind, start, line, column, value)

    def _read_number(self) -> None:
        start, line, column = self.pos, self.line, self.column
        # Take the whole run first, so "12abc" is one bad token, not two.
        while self._peek() in NAME_CHARS or self._peek() == ".":
            self._advance()
        text = self.source[start:self.pos]
        parts = text.split(".")
        valid = len(parts) <= 2 and all(
            part and set(part) <= DIGITS for part in parts)
        if not valid:
            self._error(f"malformed number '{text}'", line, column,
                        "write numbers like 42 or 3.14")
            return
        try:
            value = int(text) if len(parts) == 1 else float(text)
        except ValueError:  # Python limits very long integer strings.
            value = None
        if value is None or (isinstance(value, float) and math.isinf(value)):
            self._error("number is too large", line, column,
                        "use a smaller value")
            return
        kind = (TokenType.INT_LITERAL if len(parts) == 1
                else TokenType.FLOAT_LITERAL)
        self._add(kind, start, line, column, value)

    def _read_string(self) -> None:
        start, line, column = self.pos, self.line, self.column
        self._advance()  # opening quote
        chars: list[str] = []
        valid = True
        while self._peek() not in ("", "\n", '"'):
            escape_column = self.column
            char = self._advance()
            if char != "\\":
                chars.append(char)
            elif self._peek() in ESCAPES:
                chars.append(ESCAPES[self._advance()])
            elif self._peek() not in ("", "\n"):
                bad = self._advance()
                self._error(f"unknown escape '\\{bad}'", line, escape_column,
                            'use \\n, \\t, \\" or \\\\')
                valid = False
        if self._peek() != '"':
            self._error("unterminated string", line, column,
                        "add a closing double quote on the same line")
            return
        self._advance()  # closing quote
        if valid:
            self._add(TokenType.STRING_LITERAL, start, line, column,
                      "".join(chars))

    def _read_symbol(self) -> None:
        start, line, column = self.pos, self.line, self.column
        pair = self._peek() + self._peek(1)
        if pair in TWO_CHAR_TOKENS:
            self._advance()
            self._advance()
            self._add(TWO_CHAR_TOKENS[pair], start, line, column)
            return
        char = self._advance()
        if char in ONE_CHAR_TOKENS:
            self._add(ONE_CHAR_TOKENS[char], start, line, column)
            return
        hint = ("use 'not' or '!='" if char == "!"
                else "remove this character")
        self._error(f"invalid character {char!r}", line, column, hint)
