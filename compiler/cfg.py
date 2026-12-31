"""Split TAC into basic blocks and link them (control-flow graph)."""
from dataclasses import dataclass, field

from .intermediate_code import Instruction

JUMPS = ("jump", "jump_if_false", "jump_if_true")


@dataclass
class BasicBlock:
    """Instructions that always run together, top to bottom."""

    code: list[Instruction] = field(default_factory=list)
    successors: list[int] = field(default_factory=list)


def build_cfg(code: list[Instruction]) -> list[BasicBlock]:
    """A block starts at a label, or right after a jump or return."""
    blocks = [BasicBlock()]
    for item in code:
        if item.op == "label" and blocks[-1].code:
            blocks.append(BasicBlock())
        blocks[-1].code.append(item)
        if item.op in JUMPS or item.op == "return":
            blocks.append(BasicBlock())
    if len(blocks) > 1 and not blocks[-1].code:
        blocks.pop()

    labels = {block.code[0].target: index
              for index, block in enumerate(blocks)
              if block.code and block.code[0].op == "label"}
    # A label can be the very end of the code, with nothing after it.
    for index, block in enumerate(blocks):
        last = block.code[-1] if block.code else None
        op = last.op if last else ""
        if op in JUMPS:
            block.successors.append(labels[last.target])
        if op not in ("jump", "return") and index + 1 < len(blocks):
            block.successors.append(index + 1)
    return blocks
