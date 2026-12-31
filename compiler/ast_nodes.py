"""Abstract Syntax Tree node classes and a tree printer."""
from dataclasses import dataclass, field, fields

from .symbol_table import Symbol


@dataclass
class Node:
    """Base class: every node remembers where it started."""

    line: int
    column: int


# ----- expressions -----

@dataclass
class Expr(Node):
    # Filled in by the semantic analyzer.
    inferred_type: str | None = field(default=None, kw_only=True)


@dataclass
class Literal(Expr):
    value: int | float | str | bool
    type_name: str


@dataclass
class Name(Expr):
    name: str
    symbol: Symbol | None = field(default=None, kw_only=True)


@dataclass
class Unary(Expr):
    operator: str
    operand: Expr


@dataclass
class Binary(Expr):
    operator: str
    left: Expr
    right: Expr


@dataclass
class Call(Expr):
    name: str
    arguments: list[Expr]
    symbol: Symbol | None = field(default=None, kw_only=True)


@dataclass
class Convert(Expr):
    """A type conversion such as int(x)."""

    target: str
    value: Expr


@dataclass
class Input(Expr):
    prompt: Expr | None


# ----- statements -----

@dataclass
class Stmt(Node):
    pass


@dataclass
class Block(Stmt):
    statements: list[Stmt]


@dataclass
class VarDecl(Stmt):
    type_name: str
    name: str
    value: Expr
    symbol: Symbol | None = field(default=None, kw_only=True)


@dataclass
class Assign(Stmt):
    name: str
    value: Expr
    symbol: Symbol | None = field(default=None, kw_only=True)


@dataclass
class CallStmt(Stmt):
    call: Call


@dataclass
class Print(Stmt):
    values: list[Expr]


@dataclass
class If(Stmt):
    condition: Expr
    then_block: Block
    else_branch: "Block | If | None"


@dataclass
class While(Stmt):
    condition: Expr
    body: Block


@dataclass
class For(Stmt):
    init: VarDecl | Assign
    condition: Expr
    step: Assign
    body: Block


@dataclass
class Return(Stmt):
    value: Expr | None


@dataclass
class Param(Node):
    type_name: str
    name: str
    symbol: Symbol | None = field(default=None, kw_only=True)


@dataclass
class FunctionDecl(Stmt):
    name: str
    params: list[Param]
    return_type: str | None
    body: Block
    symbol: Symbol | None = field(default=None, kw_only=True)


@dataclass
class Program(Node):
    statements: list[Stmt]


# ----- printer -----

def children(node: Node) -> list[tuple[str, Node]]:
    """Return (label, child) pairs for a node, in source order."""
    result = []
    for item_field in fields(node):
        value = getattr(node, item_field.name)
        if isinstance(value, Node):
            result.append((item_field.name, value))
        elif isinstance(value, list):
            result.extend((item_field.name, item) for item in value)
    return result


def _describe(node: Node) -> str:
    """Node class name followed by its simple attributes."""
    details = []
    for item_field in fields(node):
        value = getattr(node, item_field.name)
        if item_field.name in ("line", "column", "symbol") or value is None:
            continue
        if not isinstance(value, (Node, list)):
            details.append(f"{item_field.name}={value!r}")
    return f"{type(node).__name__} {' '.join(details)}".rstrip()


def format_tree(node: Node, depth: int = 0, label: str = "") -> str:
    """Render the tree as indented text."""
    prefix = f"{label}: " if label else ""
    lines = [f"{'  ' * depth}{prefix}{_describe(node)}"]
    for child_label, child in children(node):
        lines.append(format_tree(child, depth + 1, child_label))
    return "\n".join(lines)
