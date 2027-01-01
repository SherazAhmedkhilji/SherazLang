# Demo script (about 8 minutes)

Rehearse once on the laptop you will present with.

| # | Do this | Say this |
|---|---|---|
| 1 | Open the web app | SherazLang is our own typed language; the cards show the six phases. |
| 2 | Run the sample with input `5` (prints 120) | It compiles to Python and runs in a separate process. |
| 3 | Open Tokens | The lexer records type, text, line and column. |
| 4 | Open AST | Deeper nodes are calculated first; this is how precedence works. |
| 5 | Open Symbol table | Each name has a kind, type and scope. |
| 6 | Paste `examples/optimize.sl`, Compile, compare Intermediate and Optimized | 2 + 3 * 4 becomes 14, the repeated expression is computed once, dead code disappears. |
| 7 | Open Python code | Python has no goto, so jumps become a loop over basic blocks. |
| 8 | Paste each error example and Compile | Each phase reports its own errors with line, column and a suggestion. |
| 9 | Run `python -m pytest` | Tests cover every phase, and random programs are compared before and after optimization. |

## Who explains what (suggested)

- Sheraz Ahmed: architecture, pipeline and demo
- Azib Iqbal: lexer and parser
- Faiz Ahmad: semantic analysis and intermediate code
- Huzaifa Imran: optimizer and code generator
