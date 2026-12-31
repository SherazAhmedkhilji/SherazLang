"""Machine-independent optimizations on TAC.

Rule followed by every pass: never change what the program prints,
reads, or which runtime error stops it.
"""
import math
import operator
from dataclasses import replace

from .cfg import build_cfg
from .intermediate_code import (Const, Instruction, IRFunction, IRProgram,
                                Operand, Temp, Var)

BINARY = {
    "+": operator.add, "-": operator.sub, "*": operator.mul,
    "/": operator.truediv, "%": operator.mod, "**": operator.pow,
    "==": operator.eq, "!=": operator.ne, "<": operator.lt,
    ">": operator.gt, "<=": operator.le, ">=": operator.ge,
}
PURE = ("neg", "not", "convert", *BINARY)
MAX_BITS, MAX_TEXT = 1000, 1000  # do not fold huge values

State = dict[Var | Temp, Const]
Code = list[Instruction]


def _key(value: Const) -> tuple[str, str]:
    """Exact identity: tells -0.0 from 0.0 and 1 from 1.0."""
    return value.type, repr(value.value)


def _is_global(operand: object) -> bool:
    return isinstance(operand, Var) and operand.is_global


def _fold(item: Instruction) -> Const | None:
    """Compute an instruction on constants, or None if unsafe."""
    if item.op not in PURE or not all(
            isinstance(arg, Const) for arg in item.args):
        return None
    values = [arg.value for arg in item.args]
    kind = item.result.type
    try:
        if item.op == "neg":
            value = -values[0]
        elif item.op == "not":
            value = not values[0]
        elif item.op == "convert":
            if kind == "string" and item.args[0].type == "bool":
                value = "true" if values[0] else "false"
            else:
                casts = {"int": int, "float": float,
                         "string": str, "bool": bool}
                value = casts[kind](values[0])
        else:
            left, right = values
            if item.op == "**" and isinstance(left, int) \
                    and isinstance(right, int):
                # Negative powers are a runtime error for ints.
                if right < 0 or left.bit_length() * right > MAX_BITS:
                    return None
            value = BINARY[item.op](left, right)
    except (ArithmeticError, ValueError):
        return None  # leave the error to happen at run time
    if isinstance(value, complex):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, str) and len(value) > MAX_TEXT:
        return None
    if type(value) is int and value.bit_length() > MAX_BITS:
        return None
    return Const(value, kind)


# ----- constant propagation and folding -----

def _transfer(item: Instruction, state: State) -> Instruction:
    """Rewrite one instruction and update the known constants."""
    args = tuple(state.get(arg, arg) if not isinstance(arg, Const) else arg
                 for arg in item.args)
    item = replace(item, args=args)
    folded = _fold(item)
    if folded is not None:
        item = Instruction("copy", item.result, (folded,))
    if item.op == "call":
        # The called function may change any global.
        for name in [name for name in state if _is_global(name)]:
            del state[name]
    if item.result is not None:
        if item.op == "copy" and isinstance(item.args[0], Const):
            state[item.result] = item.args[0]
        else:
            state.pop(item.result, None)
    return item


def propagate_constants(code: Code) -> Code:
    """A variable is constant only if every path gives the same value."""
    blocks = build_cfg(code)
    entry: list[State | None] = [None] * len(blocks)  # None: unreached
    entry[0] = {}
    work = [0]
    while work:
        index = work.pop()
        state = dict(entry[index])
        for item in blocks[index].code:
            _transfer(item, state)
        for successor in blocks[index].successors:
            old = entry[successor]
            new = dict(state) if old is None else {
                name: value for name, value in old.items()
                if name in state and _key(state[name]) == _key(value)}
            if old is None or len(new) != len(old):
                entry[successor] = new
                work.append(successor)

    result: Code = []
    for index, block in enumerate(blocks):
        state = dict(entry[index] or {})
        for item in block.code:
            item = _transfer(item, state)
            jumps_when = {"jump_if_true": True, "jump_if_false": False}
            if item.op in jumps_when and isinstance(item.args[0], Const):
                if item.args[0].value != jumps_when[item.op]:
                    continue  # never taken
                item = Instruction("jump", target=item.target)
            result.append(item)
    return result


# ----- algebraic simplification -----

def _simplify(item: Instruction) -> Instruction:
    if item.op not in BINARY:
        return item
    op, (left, right) = item.op, item.args
    kind = item.result.type

    def is_const(operand: Operand, value: object) -> bool:
        return isinstance(operand, Const) and operand.value == value

    def copy(operand: Operand) -> Instruction:
        # Only when no type conversion would be lost.
        if operand.type != kind:
            return item
        return Instruction("copy", item.result, (operand,))

    integer = left.type == right.type == kind == "int"
    # x + 0 is not safe for floats: -0.0 + 0 gives 0.0.
    if integer and op == "+" and is_const(right, 0):
        return copy(left)
    if integer and op == "+" and is_const(left, 0):
        return copy(right)
    if integer and op == "-" and is_const(right, 0):
        return copy(left)
    if op in ("*", "/", "**") and is_const(right, 1):
        return copy(left)
    if op == "*" and is_const(left, 1):
        return copy(right)
    # x * 0 is not safe for floats: inf * 0 is nan.
    zero = Const(0, "int")
    if integer and ((op == "*" and (is_const(left, 0) or is_const(right, 0)))
                    or (op == "-" and left == right)
                    or (op == "%" and is_const(right, 1))):
        return copy(zero)
    if integer and op == "**" and is_const(right, 0):
        return copy(Const(1, "int"))
    return item


def simplify_algebra(code: Code) -> Code:
    return [_simplify(item) for item in code]


# ----- copy propagation and common subexpressions -----

def eliminate_common_subexpressions(code: Code) -> Code:
    """Work inside one basic block at a time."""
    result: Code = []
    for block in build_cfg(code):
        copies: dict[Operand, Operand] = {}
        available: dict[tuple, Var | Temp] = {}

        def forget(test) -> None:
            for name, source in list(copies.items()):
                if test(name) or test(source):
                    del copies[name]
            for key, holder in list(available.items()):
                if test(holder) or any(test(arg) for arg in key[2]):
                    del available[key]

        for item in block.code:
            args = tuple(arg if isinstance(arg, Const)
                         else copies.get(arg, arg) for arg in item.args)
            item = replace(item, args=args)
            key = None
            if item.op in PURE:
                ordered = args
                numbers = all(a.type in ("int", "float") for a in args)
                if item.op in ("+", "*", "==", "!=") and numbers:
                    ordered = tuple(sorted(args, key=repr))  # a+b = b+a
                # repr tells 0.0 from -0.0, which compare as equal.
                key = (item.op, item.result.type, ordered,
                       tuple(map(repr, ordered)))
                if key in available:
                    item = Instruction("copy", item.result,
                                       (available[key],))
                    key = None
            if item.op == "call":
                forget(_is_global)
            if item.result is not None:
                forget(lambda other: other == item.result)
                if item.op == "copy" and item.args[0] != item.result:
                    copies[item.result] = item.args[0]
                elif key and item.result not in item.args:
                    available[key] = item.result
            result.append(item)
    return result


# ----- unreachable and dead code -----

def remove_unreachable(code: Code) -> Code:
    """Drop blocks no path reaches, then useless jumps and labels."""
    blocks = build_cfg(code)
    reached, work = set(), [0]
    while work:
        index = work.pop()
        if index not in reached:
            reached.add(index)
            work.extend(blocks[index].successors)
    kept = [item for index, block in enumerate(blocks)
            if index in reached for item in block.code]

    result: Code = []
    for index, item in enumerate(kept):
        following = kept[index + 1] if index + 1 < len(kept) else None
        if (item.op == "jump" and following and following.op == "label"
                and following.target == item.target):
            continue
        result.append(item)
    used = {item.target for item in result
            if item.op.startswith("jump")}
    return [item for item in result
            if item.op != "label" or item.target in used]


def _removable(item: Instruction) -> bool:
    """True if running it has no effect except setting its result."""
    if item.op in ("copy", "neg", "not"):
        return True
    if item.op == "convert":
        return item.result.type == "bool"
    if item.op in ("/", "%"):
        divisor = item.args[1]
        return isinstance(divisor, Const) and divisor.value != 0
    return item.op in BINARY and item.op != "**"


def remove_dead_code(code: Code, global_names: set[Var],
                     in_function: bool) -> Code:
    """Liveness analysis: drop values that are never read again."""
    blocks = build_cfg(code)
    # A function's globals may be read by its caller after it returns.
    at_exit = set(global_names) if in_function else set()

    def walk(index: int, live_in: list[set]) -> tuple[set, Code]:
        block = blocks[index]
        live = set() if block.successors else set(at_exit)
        for successor in block.successors:
            live |= live_in[successor]
        kept: Code = []
        for item in reversed(block.code):
            if (item.result is not None and item.result not in live
                    and _removable(item)):
                continue
            live.discard(item.result)
            if item.op == "call":
                live |= global_names  # the callee may read them
            if item.op == "return":
                live |= at_exit
            live.update(a for a in item.args if not isinstance(a, Const))
            kept.append(item)
        return live, kept[::-1]

    live_in: list[set] = [set() for _ in blocks]
    changed = True
    while changed:
        changed = False
        for index in reversed(range(len(blocks))):
            live, _ = walk(index, live_in)
            if live != live_in[index]:
                live_in[index], changed = live, True
    return [item for index in range(len(blocks))
            for item in walk(index, live_in)[1]]


# ----- driver -----

def _optimize_code(code: Code, global_names: set[Var],
                   in_function: bool) -> Code:
    for _ in range(50):  # repeat until nothing changes
        new = propagate_constants(code)
        new = simplify_algebra(new)
        new = eliminate_common_subexpressions(new)
        new = remove_unreachable(new)
        new = remove_dead_code(new, global_names, in_function)
        if list(map(str, new)) == list(map(str, code)):
            break
        code = new
    return code


def optimize(program: IRProgram) -> IRProgram:
    """Return an optimized copy; the input is left unchanged."""
    everything = program.main + [
        item for function in program.functions for item in function.code]
    global_names = {
        operand for item in everything
        for operand in (item.result, *item.args) if _is_global(operand)}
    main = _optimize_code(program.main, global_names, False)
    functions = [
        IRFunction(f.name, f.params, f.return_type,
                   _optimize_code(f.code, global_names, True))
        for f in program.functions]

    # Remove functions that are never called.
    needed: set[str] = set()
    work = [main]
    while work:
        for item in work.pop():
            if item.op == "call" and item.target not in needed:
                needed.add(item.target)
                work.extend(f.code for f in functions
                            if f.name == item.target)
    return IRProgram(main, [f for f in functions if f.name in needed])
