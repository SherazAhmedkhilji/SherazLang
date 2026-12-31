"""Run all compiler phases in order. Shared by the CLI and the GUI."""
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import ast_nodes as ast
from .code_generator import CodeGenerator
from .error_handler import CompilerError
from .intermediate_code import IRGenerator, IRProgram
from .lexer import Lexer
from .optimizer import optimize
from .parser import Parser
from .semantic_analyzer import SemanticAnalyzer
from .symbol_table import SymbolTable
from .tokens import Token

MAX_OUTPUT = 20_000  # characters of program output to keep


@dataclass
class CompilationResult:
    """What each phase produced. Phases not reached stay None."""

    tokens: list[Token] = field(default_factory=list)
    tree: ast.Program | None = None
    symbols: SymbolTable | None = None
    ir: IRProgram | None = None
    optimized: IRProgram | None = None
    python_code: str | None = None
    errors: list[CompilerError] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.python_code is not None


def compile_source(source: str) -> CompilationResult:
    """Compile source text. Never raises for bad input."""
    result = CompilationResult()
    try:
        _run_phases(source, result)
    except Exception as error:  # last line of defence against crashes
        result.python_code = None
        result.errors.append(CompilerError(
            "Internal", f"{type(error).__name__}: {error}", 1, 1,
            suggestion="this is a compiler bug; please report it"))
    return result


def _run_phases(source: str, result: CompilationResult) -> None:
    """Stop after the first phase that reports errors."""
    result.tokens, result.errors = Lexer(source).tokenize()
    if result.errors:
        return
    tree, result.errors = Parser(result.tokens, source).parse()
    if result.errors:
        return
    result.tree = tree
    result.symbols, result.errors = SemanticAnalyzer(source).analyze(tree)
    if result.errors:
        return
    result.ir = IRGenerator().generate(tree)
    result.optimized = optimize(result.ir)
    result.python_code = CodeGenerator().generate(result.optimized)


@dataclass
class RunResult:
    stdout: str
    stderr: str
    exit_code: int | None  # None means it timed out


def run_program(python_code: str, stdin: str = "",
                timeout: float = 10) -> RunResult:
    """Run generated code in a separate process, with a time limit."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "program.py"
        path.write_text(python_code, encoding="utf-8")
        out_path, err_path = Path(folder) / "out", Path(folder) / "err"
        # Output goes to files, so a flood cannot fill memory and what
        # was printed before a timeout is not lost.
        with out_path.open("wb") as out, err_path.open("wb") as err:
            try:
                exit_code = subprocess.run(
                    [sys.executable, "-u", str(path)],
                    input=stdin.encode("utf-8"), stdout=out, stderr=err,
                    timeout=timeout,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                ).returncode
            except subprocess.TimeoutExpired:
                exit_code = None
        stdout, stderr = _head(out_path), _head(err_path)
    if exit_code is None:
        stderr += (f"Stopped after {timeout} seconds "
                   "(is there an infinite loop?)")
    return RunResult(stdout, stderr, exit_code)


def _head(path: Path) -> str:
    """Read at most MAX_OUTPUT characters of a file."""
    with path.open(encoding="utf-8", errors="replace") as file:
        return file.read(MAX_OUTPUT)
