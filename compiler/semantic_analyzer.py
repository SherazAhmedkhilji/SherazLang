"""Semantic analysis: names, scopes, types and returns."""
import difflib

from . import ast_nodes as ast
from .error_handler import CompilerError
from .symbol_table import Symbol, SymbolTable

NUMERIC = ("int", "float")


def assignable(target: str, source: str) -> bool:
    """Same type, or the one implicit widening: int to float."""
    return target == source or (target == "float" and source == "int")


def always_returns(statement: ast.Stmt | None) -> bool:
    """Conservative check that every path ends in a return."""
    if isinstance(statement, ast.Return):
        return True
    if isinstance(statement, ast.Block):
        return any(always_returns(item) for item in statement.statements)
    if isinstance(statement, ast.If):
        return (always_returns(statement.then_block)
                and always_returns(statement.else_branch))
    return False


class SemanticAnalyzer:
    """Walk the AST once, annotating it and collecting errors.

    An expression whose type is unknown (None) has already been
    reported, so it causes no further errors.
    """

    def __init__(self, source: str) -> None:
        self.lines = source.replace("\r\n", "\n").split("\n")
        self.table = SymbolTable()
        self.errors: list[CompilerError] = []
        self.function: Symbol | None = None

    def analyze(self, program: ast.Program
                ) -> tuple[SymbolTable, list[CompilerError]]:
        for statement in program.statements:
            self._statement(statement)
        return self.table, self.errors

    def _error(self, node: ast.Node, message: str,
               suggestion: str) -> None:
        self.errors.append(CompilerError(
            "Semantic", message, node.line, node.column,
            self.lines[node.line - 1], suggestion))

    def _declare(self, node: ast.Node, symbol: Symbol) -> None:
        if not self.table.declare(symbol):
            self._error(node, f"'{symbol.name}' is already declared "
                        "in this scope", "use a different name")

    def _lookup(self, node: ast.Node, name: str) -> Symbol | None:
        symbol = self.table.lookup(name)
        if symbol is None:
            close = difflib.get_close_matches(
                name, self.table.visible_names(), n=1)
            hint = (f"did you mean '{close[0]}'?" if close
                    else "declare it before using it")
            self._error(node, f"'{name}' is not declared", hint)
        return symbol

    def _require(self, node: ast.Expr, target: str, what: str) -> None:
        """Check that an expression can be stored as `target`."""
        actual = self._expression(node)
        if actual and not assignable(target, actual):
            self._error(node, f"{what} needs {target}, got {actual}",
                        f"use a {target} value or convert with "
                        f"{target}(...)")

    # ----- statements -----

    def _statement(self, node: ast.Stmt) -> None:
        # Dispatch on the class name (visitor pattern).
        getattr(self, f"_visit_{type(node).__name__}")(node)

    def _visit_Block(self, node: ast.Block) -> None:
        self.table.enter_scope(f"block@{node.line}")
        for statement in node.statements:
            self._statement(statement)
        self.table.exit_scope()

    def _visit_VarDecl(self, node: ast.VarDecl) -> None:
        # Check the value first: a variable cannot initialise itself.
        self._require(node.value, node.type_name, f"'{node.name}'")
        node.symbol = Symbol(node.name, "variable", node.type_name,
                             node.line, node.column)
        self._declare(node, node.symbol)

    def _visit_Assign(self, node: ast.Assign) -> None:
        symbol = self._lookup(node, node.name)
        if symbol and symbol.kind == "function":
            self._error(node, f"cannot assign to function '{node.name}'",
                        "assign to a variable instead")
            symbol = None
        if symbol:
            node.symbol = symbol
            self._require(node.value, symbol.type_name, f"'{node.name}'")
        else:
            self._expression(node.value)

    def _visit_CallStmt(self, node: ast.CallStmt) -> None:
        self._call(node.call, needs_value=False)

    def _visit_Print(self, node: ast.Print) -> None:
        for value in node.values:
            self._expression(value)

    def _visit_If(self, node: ast.If) -> None:
        self._require(node.condition, "bool", "condition")
        self._statement(node.then_block)
        if node.else_branch:
            self._statement(node.else_branch)

    def _visit_While(self, node: ast.While) -> None:
        self._require(node.condition, "bool", "condition")
        self._statement(node.body)

    def _visit_For(self, node: ast.For) -> None:
        self.table.enter_scope(f"for@{node.line}")
        self._statement(node.init)
        self._require(node.condition, "bool", "condition")
        self._statement(node.step)
        self._statement(node.body)
        self.table.exit_scope()

    def _visit_Return(self, node: ast.Return) -> None:
        if self.function is None:
            self._error(node, "'return' outside a function",
                        "remove it or move it into a function")
            if node.value:
                self._expression(node.value)
            return
        expected = self.function.type_name
        if expected == "void":
            if node.value:
                self._expression(node.value)
                self._error(node, f"'{self.function.name}' returns no "
                            "value", "use 'return;' or add '-> type'")
        elif node.value is None:
            self._error(node, f"'{self.function.name}' must return "
                        f"{expected}", "add a value after 'return'")
        else:
            self._require(node.value, expected, "return value")

    def _visit_FunctionDecl(self, node: ast.FunctionDecl) -> None:
        symbol = Symbol(
            node.name, "function", node.return_type or "void",
            node.line, node.column,
            param_types=tuple(p.type_name for p in node.params))
        # Declared before the body, so recursion works.
        self._declare(node, symbol)
        node.symbol = symbol
        self.function = symbol
        self.table.enter_scope(node.name)
        for param in node.params:
            param.symbol = Symbol(param.name, "parameter", param.type_name,
                                  param.line, param.column)
            self._declare(param, param.symbol)
        # Parameters and the body's top level share one scope.
        for statement in node.body.statements:
            self._statement(statement)
        self.table.exit_scope()
        self.function = None
        if node.return_type and not always_returns(node.body):
            self._error(node, f"'{node.name}' does not return a value on "
                        "every path", "add a return at the end")

    # ----- expressions: each returns a type name or None -----

    def _expression(self, node: ast.Expr) -> str | None:
        node.inferred_type = getattr(
            self, f"_type_{type(node).__name__}")(node)
        return node.inferred_type

    def _type_Literal(self, node: ast.Literal) -> str:
        return node.type_name

    def _type_Name(self, node: ast.Name) -> str | None:
        symbol = self._lookup(node, node.name)
        if symbol is None:
            return None
        if symbol.kind == "function":
            self._error(node, f"'{node.name}' is a function",
                        "call it with parentheses")
            return None
        node.symbol = symbol
        return symbol.type_name

    def _type_Unary(self, node: ast.Unary) -> str | None:
        operand = self._expression(node.operand)
        if operand is None:
            return None
        allowed = ("bool",) if node.operator == "not" else NUMERIC
        if operand in allowed:
            return operand
        self._error(node, f"'{node.operator}' cannot be used on {operand}",
                    f"use a {' or '.join(allowed)} value")
        return None

    def _type_Binary(self, node: ast.Binary) -> str | None:
        left = self._expression(node.left)
        right = self._expression(node.right)
        if left is None or right is None:
            return None
        operator = node.operator
        numeric = left in NUMERIC and right in NUMERIC
        result = None
        if operator in ("and", "or"):
            result = "bool" if left == right == "bool" else None
        elif operator in ("==", "!="):
            result = "bool" if numeric or left == right else None
        elif operator in ("<", ">", "<=", ">="):
            strings = left == right == "string"
            result = "bool" if numeric or strings else None
        elif operator == "+" and left == right == "string":
            result = "string"
        elif numeric:
            is_float = operator == "/" or "float" in (left, right)
            result = "float" if is_float else "int"
        if result is None:
            self._error(node, f"'{operator}' cannot combine {left} and "
                        f"{right}", "convert one side to a matching type")
        return result

    def _type_Call(self, node: ast.Call) -> str | None:
        return self._call(node, needs_value=True)

    def _call(self, node: ast.Call, needs_value: bool) -> str | None:
        symbol = self._lookup(node, node.name)
        if symbol and symbol.kind != "function":
            self._error(node, f"'{node.name}' is not a function",
                        "remove the parentheses")
            symbol = None
        if symbol is None:
            for argument in node.arguments:
                self._expression(argument)
            return None
        expected = symbol.param_types
        if len(node.arguments) != len(expected):
            self._error(node, f"'{node.name}' takes {len(expected)} "
                        f"argument(s), got {len(node.arguments)}",
                        "match the function declaration")
            for argument in node.arguments:
                self._expression(argument)
        else:
            for number, (argument, type_name) in enumerate(
                    zip(node.arguments, expected), start=1):
                self._require(argument, type_name,
                              f"argument {number} of '{node.name}'")
        node.symbol = symbol
        node.inferred_type = symbol.type_name
        if symbol.type_name == "void":
            if needs_value:
                self._error(node, f"'{node.name}' returns no value",
                            "call it on its own line")
            return None
        return symbol.type_name

    def _type_Convert(self, node: ast.Convert) -> str | None:
        source = self._expression(node.value)
        if node.target == "bool" and source == "string":
            self._error(node, "cannot convert string to bool",
                        'compare instead, e.g. s == "true"')
        return node.target

    def _type_Input(self, node: ast.Input) -> str:
        if node.prompt:
            self._require(node.prompt, "string", "input prompt")
        return "string"
