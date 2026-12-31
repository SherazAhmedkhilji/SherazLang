"""Scoped symbol table used by semantic analysis."""
from dataclasses import dataclass


@dataclass
class Symbol:
    """One declared variable, parameter or function."""

    name: str
    kind: str                    # "variable", "parameter" or "function"
    type_name: str               # for functions: return type or "void"
    line: int
    column: int
    scope: str = "global"
    unique_name: str = ""        # distinct even when names are shadowed
    param_types: tuple[str, ...] = ()


class SymbolTable:
    """A stack of scopes, searched from the innermost outwards."""

    def __init__(self) -> None:
        self._scopes: list[tuple[str, dict[str, Symbol]]] = [("global", {})]
        self._name_counts: dict[str, int] = {}
        self.all_symbols: list[Symbol] = []

    def enter_scope(self, label: str) -> None:
        self._scopes.append((label, {}))

    def exit_scope(self) -> None:
        self._scopes.pop()

    def declare(self, symbol: Symbol) -> bool:
        """Add to the current scope; False if the name is taken there."""
        label, names = self._scopes[-1]
        if symbol.name in names:
            return False
        count = self._name_counts.get(symbol.name, 0)
        self._name_counts[symbol.name] = count + 1
        symbol.scope = label
        symbol.unique_name = (f"{symbol.name}@{count}" if count
                              else symbol.name)
        names[symbol.name] = symbol
        self.all_symbols.append(symbol)
        return True

    def lookup(self, name: str) -> Symbol | None:
        for _, names in reversed(self._scopes):
            if name in names:
                return names[name]
        return None

    def visible_names(self) -> list[str]:
        return [name for _, names in self._scopes for name in names]

    def format(self) -> str:
        """Table of every symbol, including ones from closed scopes."""
        rows = [f"{'NAME':<14}{'KIND':<11}{'TYPE':<8}"
                f"{'SCOPE':<14}{'LINE':<6}PARAMETERS"]
        for symbol in self.all_symbols:
            rows.append(
                f"{symbol.name:<14}{symbol.kind:<11}{symbol.type_name:<8}"
                f"{symbol.scope:<14}{symbol.line:<6}"
                f"{', '.join(symbol.param_types)}".rstrip())
        return "\n".join(rows)
