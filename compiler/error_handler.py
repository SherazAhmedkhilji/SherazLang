"""Structured compiler errors used by every phase."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CompilerError:
    """A single error with its location and a suggested fix."""

    category: str
    message: str
    line: int
    column: int
    source_line: str = ""
    suggestion: str = ""

    def format(self) -> str:
        """Return a readable report with a caret under the column."""
        report = [
            f"{self.category} error at line {self.line}, "
            f"column {self.column}: {self.message}"
        ]
        if self.source_line:
            # Keep tabs so the caret stays aligned with the source.
            padding = "".join(
                char if char == "\t" else " "
                for char in self.source_line[: self.column - 1]
            )
            report.append(f"    {self.source_line}")
            report.append(f"    {padding}^")
        if self.suggestion:
            report.append(f"  Suggestion: {self.suggestion}")
        return "\n".join(report)
