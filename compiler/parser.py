"""Recursive-descent parser: tokens in, AST out."""
from . import ast_nodes as ast
from .error_handler import CompilerError
from .tokens import Token, TokenType as T

MAX_TREE_DEPTH = 200
TYPES = (T.INT, T.FLOAT, T.STRING, T.BOOL)
COMPARISONS = (T.EQUAL, T.NOT_EQUAL, T.LESS, T.GREATER,
               T.LESS_EQUAL, T.GREATER_EQUAL)
STATEMENT_STARTS = TYPES + (
    T.FUNC, T.IF, T.WHILE, T.FOR, T.RETURN, T.PRINT, T.LBRACE)
LITERAL_TYPES = {
    T.INT_LITERAL: "int", T.FLOAT_LITERAL: "float",
    T.STRING_LITERAL: "string", T.TRUE: "bool", T.FALSE: "bool",
}


class ParseError(Exception):
    """Unwinds to the nearest statement so parsing can resume."""


class Parser:
    """One method per grammar rule, using one or two tokens lookahead."""

    def __init__(self, tokens: list[Token], source: str) -> None:
        self.tokens = tokens
        self.lines = source.replace("\r\n", "\n").split("\n")
        self.pos = 0
        self.errors: list[CompilerError] = []

    def parse(self) -> tuple[ast.Program, list[CompilerError]]:
        """program = { function | statement } ;"""
        statements: list[ast.Stmt] = []
        try:
            while not self._check(T.EOF):
                statement = self._recoverable(top_level=True)
                if statement:
                    statements.append(statement)
            program = ast.Program(1, 1, statements)
            if not self.errors and _too_deep(program):
                self._report_depth()
        except RecursionError:
            program = ast.Program(1, 1, [])
            self._report_depth()
        return program, self.errors

    # ----- token helpers -----

    @property
    def _current(self) -> Token:
        return self.tokens[self.pos]

    def _check(self, *kinds: T) -> bool:
        return self._current.type in kinds

    def _advance(self) -> Token:
        token = self._current
        if token.type is not T.EOF:
            self.pos += 1
        return token

    def _match(self, *kinds: T) -> Token | None:
        return self._advance() if self._check(*kinds) else None

    def _expect(self, kind: T, what: str) -> Token:
        if self._check(kind):
            return self._advance()
        raise self._fail(f"expected {what}", f"add {what}",
                         after_previous=kind is T.SEMICOLON)

    def _fail(self, message: str, suggestion: str,
              after_previous: bool = False) -> ParseError:
        """Record an error and return the exception to raise."""
        if after_previous and self.pos > 0:
            # A missing ';' belongs at the end of the previous token.
            previous = self.tokens[self.pos - 1]
            line = previous.line
            column = previous.column + len(previous.lexeme)
        else:
            line, column = self._current.line, self._current.column
            found = self._current.lexeme or "end of file"
            message += f", found '{found}'"
        self.errors.append(CompilerError(
            "Syntax", message, line, column,
            self.lines[line - 1], suggestion))
        return ParseError()

    def _report_depth(self) -> None:
        self.errors.append(CompilerError(
            "Syntax", "program is nested too deeply", 1, 1,
            suggestion="split long expressions into smaller ones"))

    # ----- error recovery (panic mode) -----

    def _recoverable(self, top_level: bool) -> ast.Stmt | None:
        start = self.pos
        try:
            if top_level and self._check(T.FUNC):
                return self._function()
            return self._statement()
        except ParseError:
            self._synchronize(start, top_level)
            return None

    def _synchronize(self, start: int, top_level: bool) -> None:
        """Skip tokens until a likely statement boundary."""
        if self.pos == start and (top_level or not self._check(T.RBRACE)):
            self._advance()  # always make progress
        while not self._check(T.EOF):
            previous = self.tokens[self.pos - 1]
            if previous.type is T.SEMICOLON:
                return
            if self._check(*STATEMENT_STARTS):
                return
            if (self._current.line > previous.line
                    and self._check(T.IDENTIFIER)):
                return
            if self._check(T.RBRACE) and not top_level:
                return
            self._advance()

    # ----- declarations and statements -----

    def _type(self) -> str:
        if self._check(*TYPES):
            return self._advance().lexeme
        raise self._fail("expected a type",
                         "use int, float, string or bool")

    def _function(self) -> ast.FunctionDecl:
        start = self._advance()  # func
        name = self._expect(T.IDENTIFIER, "a function name").lexeme
        self._expect(T.LPAREN, "'('")
        params: list[ast.Param] = []
        if not self._check(T.RPAREN):
            while True:
                first = self._current
                type_name = self._type()
                param = self._expect(T.IDENTIFIER, "a parameter name")
                params.append(ast.Param(
                    first.line, first.column, type_name, param.lexeme))
                if not self._match(T.COMMA):
                    break
        self._expect(T.RPAREN, "')'")
        return_type = self._type() if self._match(T.ARROW) else None
        return ast.FunctionDecl(start.line, start.column, name, params,
                                return_type, self._block())

    def _block(self) -> ast.Block:
        start = self._expect(T.LBRACE, "'{'")
        statements: list[ast.Stmt] = []
        while not self._check(T.RBRACE, T.EOF):
            statement = self._recoverable(top_level=False)
            if statement:
                statements.append(statement)
        self._expect(T.RBRACE, "'}'")
        return ast.Block(start.line, start.column, statements)

    def _statement(self) -> ast.Stmt:
        kind = self._current.type
        if kind is T.IF:
            return self._if()
        if kind is T.WHILE:
            return self._while()
        if kind is T.FOR:
            return self._for()
        if kind is T.LBRACE:
            return self._block()
        if kind in TYPES:
            statement = self._var_decl()
        elif kind is T.PRINT:
            statement = self._print()
        elif kind is T.RETURN:
            statement = self._return()
        elif kind is T.IDENTIFIER:
            statement = self._assign_or_call()
        elif kind is T.FUNC:
            raise self._fail("functions are only allowed at top level",
                             "move the function outside this block")
        else:
            raise self._fail("expected a statement",
                             "check for a stray or missing symbol")
        self._expect(T.SEMICOLON, "';'")
        return statement

    def _var_decl(self) -> ast.VarDecl:
        start = self._current
        type_name = self._type()
        name = self._expect(T.IDENTIFIER, "a variable name").lexeme
        self._expect(T.ASSIGN, "'=' (variables need an initial value)")
        return ast.VarDecl(start.line, start.column, type_name, name,
                           self._expression())

    def _assignment(self) -> ast.Assign:
        name = self._expect(T.IDENTIFIER, "a variable name")
        self._expect(T.ASSIGN, "'='")
        return ast.Assign(name.line, name.column, name.lexeme,
                          self._expression())

    def _assign_or_call(self) -> ast.Stmt:
        # The second token decides which rule applies.
        if self.tokens[self.pos + 1].type is T.LPAREN:
            call = self._call()
            return ast.CallStmt(call.line, call.column, call)
        return self._assignment()

    def _print(self) -> ast.Print:
        start = self._advance()
        self._expect(T.LPAREN, "'('")
        values = [self._expression()]
        while self._match(T.COMMA):
            values.append(self._expression())
        self._expect(T.RPAREN, "')'")
        return ast.Print(start.line, start.column, values)

    def _return(self) -> ast.Return:
        start = self._advance()
        value = None if self._check(T.SEMICOLON) else self._expression()
        return ast.Return(start.line, start.column, value)

    def _condition(self) -> ast.Expr:
        self._expect(T.LPAREN, "'('")
        condition = self._expression()
        self._expect(T.RPAREN, "')'")
        return condition

    def _if(self) -> ast.If:
        start = self._advance()
        condition = self._condition()
        then_block = self._block()
        else_branch = None
        if self._match(T.ELSE):
            else_branch = (self._if() if self._check(T.IF)
                           else self._block())
        return ast.If(start.line, start.column, condition, then_block,
                      else_branch)

    def _while(self) -> ast.While:
        start = self._advance()
        condition = self._condition()
        return ast.While(start.line, start.column, condition,
                         self._block())

    def _for(self) -> ast.For:
        start = self._advance()
        self._expect(T.LPAREN, "'('")
        init = (self._var_decl() if self._check(*TYPES)
                else self._assignment())
        self._expect(T.SEMICOLON, "';'")
        condition = self._expression()
        self._expect(T.SEMICOLON, "';'")
        step = self._assignment()
        self._expect(T.RPAREN, "')'")
        return ast.For(start.line, start.column, init, condition, step,
                       self._block())

    # ----- expressions, lowest precedence first -----

    def _binary(self, operand, *operators: T) -> ast.Expr:
        """Parse a left-associative level: operand { op operand }."""
        node = operand()
        while token := self._match(*operators):
            node = ast.Binary(token.line, token.column, token.lexeme,
                              node, operand())
        return node

    def _expression(self) -> ast.Expr:
        return self._binary(self._and, T.OR)

    def _and(self) -> ast.Expr:
        return self._binary(self._not, T.AND)

    def _not(self) -> ast.Expr:
        if token := self._match(T.NOT):
            return ast.Unary(token.line, token.column, "not", self._not())
        return self._comparison()

    def _comparison(self) -> ast.Expr:
        node = self._additive()
        if token := self._match(*COMPARISONS):
            node = ast.Binary(token.line, token.column, token.lexeme,
                              node, self._additive())
            if self._check(*COMPARISONS):
                raise self._fail("comparisons cannot be chained",
                                 "join two comparisons with 'and'")
        return node

    def _additive(self) -> ast.Expr:
        return self._binary(self._term, T.PLUS, T.MINUS)

    def _term(self) -> ast.Expr:
        return self._binary(self._unary, T.STAR, T.SLASH, T.PERCENT)

    def _unary(self) -> ast.Expr:
        if token := self._match(T.MINUS):
            return ast.Unary(token.line, token.column, "-", self._unary())
        return self._power()

    def _power(self) -> ast.Expr:
        node = self._primary()
        if token := self._match(T.POWER):
            # Recursing through _unary makes ** right-associative.
            node = ast.Binary(token.line, token.column, "**",
                              node, self._unary())
        return node

    def _call(self) -> ast.Call:
        name = self._advance()
        self._expect(T.LPAREN, "'('")
        arguments: list[ast.Expr] = []
        if not self._check(T.RPAREN):
            arguments.append(self._expression())
            while self._match(T.COMMA):
                arguments.append(self._expression())
        self._expect(T.RPAREN, "')'")
        return ast.Call(name.line, name.column, name.lexeme, arguments)

    def _primary(self) -> ast.Expr:
        token = self._current
        line, column = token.line, token.column
        if token.type in LITERAL_TYPES:
            self._advance()
            return ast.Literal(line, column, token.value,
                               LITERAL_TYPES[token.type])
        if token.type is T.IDENTIFIER:
            if self.tokens[self.pos + 1].type is T.LPAREN:
                return self._call()
            self._advance()
            return ast.Name(line, column, token.lexeme)
        if token.type in TYPES:
            self._advance()
            return ast.Convert(line, column, token.lexeme,
                               self._condition())
        if token.type is T.INPUT:
            self._advance()
            self._expect(T.LPAREN, "'('")
            prompt = (None if self._check(T.RPAREN)
                      else self._expression())
            self._expect(T.RPAREN, "')'")
            return ast.Input(line, column, prompt)
        if token.type is T.LPAREN:
            return self._condition()
        raise self._fail("expected an expression",
                         "add a value, variable or '(' here")


def _too_deep(root: ast.Node) -> bool:
    """Check depth without recursion, to protect later phases."""
    stack = [(root, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > MAX_TREE_DEPTH:
            return True
        stack.extend((child, depth + 1) for _, child in ast.children(node))
    return False
