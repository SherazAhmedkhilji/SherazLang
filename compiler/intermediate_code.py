"""Three-address code (TAC) and the generator that builds it."""
from dataclasses import dataclass, field

from . import ast_nodes as ast
from .symbol_table import Symbol


# ----- operands -----

@dataclass(frozen=True)
class Const:
    value: int | float | str | bool
    type: str

    def __str__(self) -> str:
        if self.type == "bool":
            return "true" if self.value else "false"
        if self.type == "string":
            escaped = (self.value.replace("\\", "\\\\").replace('"', '\\"')
                       .replace("\n", "\\n").replace("\t", "\\t"))
            return f'"{escaped}"'
        return repr(self.value)


@dataclass(frozen=True)
class Var:
    name: str
    type: str
    is_global: bool = False

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class Temp:
    number: int
    type: str

    def __str__(self) -> str:
        return f"$t{self.number}"  # '$' cannot clash with user names


Operand = Const | Var | Temp


@dataclass
class Instruction:
    """One TAC instruction.

    op is one of: copy, neg, not, convert, input, print, param, call,
    return, label, jump, jump_if_false, jump_if_true, or a binary
    operator such as + or <=.
    """

    op: str
    result: Var | Temp | None = None
    args: tuple[Operand, ...] = ()
    target: str = ""  # label or function name

    def __str__(self) -> str:
        op, args = self.op, self.args
        values = ", ".join(map(str, args))
        if op == "label":
            return f"{self.target}:"
        if op == "jump":
            return f"goto {self.target}"
        if op in ("jump_if_false", "jump_if_true"):
            test = "ifFalse" if op == "jump_if_false" else "if"
            return f"{test} {args[0]} goto {self.target}"
        if op in ("print", "param", "return"):
            return f"{op} {values}".rstrip()
        if op == "call":
            call = f"call {self.target}, {len(args)}"
            return f"{self.result} = {call}" if self.result else call
        if op == "copy":
            return f"{self.result} = {args[0]}"
        if op in ("neg", "not"):
            sign = "-" if op == "neg" else "not "
            return f"{self.result} = {sign}{args[0]}"
        if op == "convert":
            return f"{self.result} = {self.result.type}({args[0]})"
        if op == "input":
            return f"{self.result} = input {values}".rstrip()
        return f"{self.result} = {args[0]} {op} {args[1]}"


@dataclass
class IRFunction:
    name: str
    params: list[Var]
    return_type: str
    code: list[Instruction] = field(default_factory=list)


@dataclass
class IRProgram:
    main: list[Instruction] = field(default_factory=list)
    functions: list[IRFunction] = field(default_factory=list)

    def format(self) -> str:
        blocks = [(f"func {f.name}({', '.join(map(str, f.params))}):",
                   f.code) for f in self.functions]
        blocks.append(("main:", self.main))
        lines = []
        for title, code in blocks:
            lines.append(title)
            lines.extend(
                f"{item}" if item.op == "label" else f"    {item}"
                for item in code)
        return "\n".join(lines)


def _has_call(node: ast.Node) -> bool:
    return isinstance(node, ast.Call) or any(
        _has_call(child) for _, child in ast.children(node))


class IRGenerator:
    """Translate a semantically valid AST into TAC.

    args of a call instruction also list the values passed by the
    preceding param instructions, so later phases need not count back.
    """

    def __init__(self) -> None:
        self.program = IRProgram()
        self.code = self.program.main
        self.temp_count = 0
        self.label_count = 0

    def generate(self, tree: ast.Program) -> IRProgram:
        for statement in tree.statements:
            self._statement(statement)
        return self.program

    # ----- helpers -----

    def _emit(self, op: str, result: Var | Temp | None = None,
              *args: Operand, target: str = "") -> None:
        self.code.append(Instruction(op, result, args, target))

    def _temp(self, type_name: str) -> Temp:
        self.temp_count += 1
        return Temp(self.temp_count, type_name)

    def _label(self) -> str:
        self.label_count += 1
        return f"L{self.label_count}"

    def _place(self, label: str) -> None:
        self._emit("label", target=label)

    @staticmethod
    def _var(symbol: Symbol) -> Var:
        return Var(symbol.unique_name, symbol.type_name,
                   symbol.scope == "global")

    def _widen(self, operand: Operand, target: str) -> Operand:
        """Make the implicit int-to-float conversion explicit."""
        if target != "float" or operand.type != "int":
            return operand
        if isinstance(operand, Const) and abs(operand.value) < 2 ** 53:
            return Const(float(operand.value), "float")
        temp = self._temp("float")
        self._emit("convert", temp, operand)
        return temp

    def _values(self, nodes: list[ast.Expr]) -> list[Operand]:
        """Evaluate left to right.

        A later function call may change a global, so an earlier global
        operand is first saved in a temporary.
        """
        operands = []
        for index, node in enumerate(nodes):
            operand = self._expression(node)
            if (isinstance(operand, Var) and operand.is_global
                    and any(map(_has_call, nodes[index + 1:]))):
                saved = self._temp(operand.type)
                self._emit("copy", saved, operand)
                operand = saved
            operands.append(operand)
        return operands

    # ----- statements -----

    def _statement(self, node: ast.Stmt) -> None:
        getattr(self, f"_gen_{type(node).__name__}")(node)

    def _gen_Block(self, node: ast.Block) -> None:
        for statement in node.statements:
            self._statement(statement)

    def _store(self, symbol: Symbol, value: ast.Expr) -> None:
        operand = self._widen(self._expression(value), symbol.type_name)
        self._emit("copy", self._var(symbol), operand)

    def _gen_VarDecl(self, node: ast.VarDecl) -> None:
        self._store(node.symbol, node.value)

    def _gen_Assign(self, node: ast.Assign) -> None:
        self._store(node.symbol, node.value)

    def _gen_CallStmt(self, node: ast.CallStmt) -> None:
        self._call(node.call, keep=False)

    def _gen_Print(self, node: ast.Print) -> None:
        self._emit("print", None, *self._values(node.values))

    def _gen_If(self, node: ast.If) -> None:
        otherwise = self._label()
        self._emit("jump_if_false", None,
                   self._expression(node.condition), target=otherwise)
        self._statement(node.then_block)
        if node.else_branch is None:
            self._place(otherwise)
            return
        end = self._label()
        self._emit("jump", target=end)
        self._place(otherwise)
        self._statement(node.else_branch)
        self._place(end)

    def _loop(self, condition: ast.Expr, *body: ast.Stmt) -> None:
        start, end = self._label(), self._label()
        self._place(start)
        self._emit("jump_if_false", None,
                   self._expression(condition), target=end)
        for statement in body:
            self._statement(statement)
        self._emit("jump", target=start)
        self._place(end)

    def _gen_While(self, node: ast.While) -> None:
        self._loop(node.condition, node.body)

    def _gen_For(self, node: ast.For) -> None:
        self._statement(node.init)
        self._loop(node.condition, node.body, node.step)

    def _gen_Return(self, node: ast.Return) -> None:
        if node.value is None:
            self._emit("return")
            return
        operand = self._expression(node.value)
        self._emit("return", None,
                   self._widen(operand, self.return_type))

    def _gen_FunctionDecl(self, node: ast.FunctionDecl) -> None:
        function = IRFunction(
            node.symbol.unique_name,
            [self._var(p.symbol) for p in node.params],
            node.symbol.type_name)
        self.program.functions.append(function)
        self.code, self.return_type = function.code, function.return_type
        self._gen_Block(node.body)
        if not function.code or function.code[-1].op != "return":
            self._emit("return")
        self.code = self.program.main

    # ----- expressions: each returns the operand holding its value -----

    def _expression(self, node: ast.Expr) -> Operand:
        return getattr(self, f"_gen_{type(node).__name__}")(node)

    def _gen_Literal(self, node: ast.Literal) -> Const:
        return Const(node.value, node.type_name)

    def _gen_Name(self, node: ast.Name) -> Var:
        return self._var(node.symbol)

    def _gen_Unary(self, node: ast.Unary) -> Temp:
        operand = self._expression(node.operand)
        result = self._temp(node.inferred_type)
        self._emit("neg" if node.operator == "-" else "not",
                   result, operand)
        return result

    def _gen_Binary(self, node: ast.Binary) -> Temp:
        if node.operator in ("and", "or"):
            return self._short_circuit(node)
        left, right = self._values([node.left, node.right])
        result = self._temp(node.inferred_type)
        self._emit(node.operator, result, left, right)
        return result

    def _short_circuit(self, node: ast.Binary) -> Temp:
        """Skip the right side when the left side decides the result."""
        result, end = self._temp("bool"), self._label()
        self._emit("copy", result, self._expression(node.left))
        jump = "jump_if_false" if node.operator == "and" else "jump_if_true"
        self._emit(jump, None, result, target=end)
        self._emit("copy", result, self._expression(node.right))
        self._place(end)
        return result

    def _call(self, node: ast.Call, keep: bool) -> Temp | None:
        values = self._values(node.arguments)
        # Evaluate every argument before the first param instruction,
        # so the params of nested calls never interleave.
        arguments = [self._widen(value, type_name) for value, type_name
                     in zip(values, node.symbol.param_types)]
        for argument in arguments:
            self._emit("param", None, argument)
        # Numbered after the arguments, so temporaries read in order.
        result = self._temp(node.inferred_type) if keep else None
        self._emit("call", result, *arguments,
                   target=node.symbol.unique_name)
        return result

    def _gen_Call(self, node: ast.Call) -> Temp:
        return self._call(node, keep=True)

    def _gen_Convert(self, node: ast.Convert) -> Temp:
        operand = self._expression(node.value)
        result = self._temp(node.target)
        self._emit("convert", result, operand)
        return result

    def _gen_Input(self, node: ast.Input) -> Temp:
        prompt = [self._expression(node.prompt)] if node.prompt else []
        result = self._temp("string")
        self._emit("input", result, *prompt)
        return result
