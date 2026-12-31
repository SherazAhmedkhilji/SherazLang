"""Command-line interface for the SherazLang compiler."""
import argparse
import subprocess
import sys
from pathlib import Path

from compiler.ast_nodes import format_tree
from compiler.compiler_pipeline import CompilationResult, compile_source


def token_table(result: CompilationResult) -> str | None:
    if not result.tokens:
        return None
    rows = [f"{'LINE':<6}{'COL':<6}{'TYPE':<16}LEXEME"]
    rows += [f"{t.line:<6}{t.column:<6}{t.type.name:<16}{t.lexeme}"
             for t in result.tokens]
    return "\n".join(rows)


# flag -> (help text, function returning the text, or None)
VIEWS = {
    "tokens": ("token table", token_table),
    "ast": ("abstract syntax tree",
            lambda r: r.tree and format_tree(r.tree)),
    "symbols": ("symbol table",
                lambda r: r.symbols and r.symbols.format()),
    "ir": ("three-address code", lambda r: r.ir and r.ir.format()),
    "opt": ("optimized code",
            lambda r: r.optimized and r.optimized.format()),
    "python": ("generated Python", lambda r: r.python_code),
}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SherazLang compiler. With no option, builds the file.")
    parser.add_argument("file", type=Path, help="path to a .sl source file")
    group = parser.add_mutually_exclusive_group()
    for name, (description, _) in VIEWS.items():
        group.add_argument(f"--{name}", action="store_true",
                           help=f"show the {description}")
    group.add_argument("--build", action="store_true",
                       help="write the Python program to output/")
    group.add_argument("--run", action="store_true",
                       help="build the program and run it")
    return parser.parse_args()


def main() -> int:
    args = parse_arguments()
    # Never crash on a console that lacks some characters.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    try:
        source = args.file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read {args.file}: {error}", file=sys.stderr)
        return 2

    result = compile_source(source)
    view = next((name for name in VIEWS if getattr(args, name)), None)
    if view:
        # Earlier stages can be shown even if a later phase failed.
        text = VIEWS[view][1](result)
        if text:
            print(text, flush=True)
    if result.errors:
        print("\n\n".join(error.format() for error in result.errors),
              file=sys.stderr)
        return 1
    if view:
        return 0

    target = Path("output") / f"{args.file.stem}.py"
    try:
        target.parent.mkdir(exist_ok=True)
        target.write_text(result.python_code, encoding="utf-8")
    except OSError as error:
        print(f"Cannot write {target}: {error}", file=sys.stderr)
        return 2
    if args.run:  # no time limit: the user can type input or Ctrl+C
        try:
            return subprocess.run(
                [sys.executable, str(target)]).returncode
        except KeyboardInterrupt:
            return 130
    print(f"Created {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
