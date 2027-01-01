# SherazLang Compiler

A compiler for SherazLang, a small statically typed language, written in Python. Compiler Construction semester project.

**Members:** Sheraz Ahmed, Azib Iqbal, Faiz Ahmad, Huzaifa Imran  
**Teacher:** Sir Ubaid Zaman

## Objectives

- Build all six compiler phases from scratch.
- Report lexical, syntax and semantic errors clearly.
- Optimize without changing what a program does.
- Provide a command line and a web interface.

## Architecture

```mermaid
flowchart TD
    S[Source .sl] --> L[Lexer]
    L -- tokens --> P[Parser]
    P -- AST --> A[Semantic analyzer]
    A -- typed AST and symbols --> I[IR generator]
    I -- TAC --> O[Optimizer]
    O -- optimized TAC --> G[Code generator]
    G -- Python file --> R[Separate Python process]
```

`compiler/compiler_pipeline.py` passes each result to the next phase and stops at the first phase with errors.

## The six phases

| Phase | File | What it does |
|---|---|---|
| Lexical analysis | `lexer.py` | Scans characters into tokens with line and column |
| Syntax analysis | `parser.py` | Recursive descent; builds the AST; panic-mode recovery |
| Semantic analysis | `semantic_analyzer.py` | Scopes, declarations, types, function calls, returns |
| Intermediate code | `intermediate_code.py` | Three-address code with temporaries and labels |
| Optimization | `optimizer.py`, `cfg.py` | Constant folding and propagation, algebraic simplification, common subexpressions, unreachable and dead code |
| Code generation | `code_generator.py` | Python code; jumps become a loop over basic blocks |

## Technologies

Python 3.12 (tested), Streamlit for the web interface, pytest for testing. No `eval()` or `exec()`.

## Installation and execution

```bash
pip install -r requirements.txt
python -m streamlit run app.py               # web interface
python main.py examples/loops.sl --run       # compile and run
python main.py examples/loops.sl --ir        # also --tokens --ast --symbols --opt --python
python -m pytest                             # tests
```

## Language

- Types: `int`, `float`, `string`, `bool`. Every variable needs an initial value.
- `int` widens to `float`; `/` always gives `float`; conditions must be `bool`.
- Operators, lowest first: `or`, `and`, `not`, comparisons, `+ -`, `* / %`, unary `-`, `**`.
- `input()` returns a string; convert with `int()`, `float()`, `string()`, `bool()`.
- Functions are top-level and declared before use. Comments are `//` and `/* */`.

## Grammar

```ebnf
program     = { function | statement } ;
function    = "func" IDENT "(" [ type IDENT { "," type IDENT } ] ")" [ "->" type ] block ;
type        = "int" | "float" | "string" | "bool" ;
block       = "{" { statement } "}" ;
statement   = var_decl ";" | assignment ";" | call ";" | print ";" | return ";"
            | if | while | for | block ;
var_decl    = type IDENT "=" expr ;
assignment  = IDENT "=" expr ;
print       = "print" "(" expr { "," expr } ")" ;
return      = "return" [ expr ] ;
if          = "if" "(" expr ")" block [ "else" ( block | if ) ] ;
while       = "while" "(" expr ")" block ;
for         = "for" "(" ( var_decl | assignment ) ";" expr ";" assignment ")" block ;
expr        = and_expr { "or" and_expr } ;
and_expr    = not_expr { "and" not_expr } ;
not_expr    = "not" not_expr | comparison ;
comparison  = additive [ ("=="|"!="|"<"|">"|"<="|">=") additive ] ;
additive    = term { ("+"|"-") term } ;
term        = unary { ("*"|"/"|"%") unary } ;
unary       = "-" unary | power ;
power       = primary [ "**" unary ] ;
primary     = INT | FLOAT | STRING | "true" | "false" | IDENT | call
            | type "(" expr ")" | "input" "(" [ expr ] ")" | "(" expr ")" ;
call        = IDENT "(" [ expr { "," expr } ] ")" ;
```

## Sample programs and output

### examples/hello.sl

```c
// My first SherazLang program
string name = "Sheraz";
print("Hello", name);
```

Output:

```text
Hello Sheraz
```

### examples/arithmetic.sl

```c
int a = 17;
int b = 5;
print(a + b, a - b, a * b);
print(a / b, a % b, b ** 2);
```

Output:

```text
22 12 85
3.4 2 25
```

### examples/conditions.sl

```c
int marks = 72;
if (marks >= 80) {
    print("A");
} else if (marks >= 70 and marks < 80) {
    print("B");
} else {
    print("C");
}
```

Output:

```text
B
```

### examples/loops.sl

```c
int sum = 0;
for (int i = 1; i <= 10; i = i + 1) {
    sum = sum + i;
}
print("Sum:", sum);
int n = 3;
while (n > 0) {
    print(n);
    n = n - 1;
}
```

Output:

```text
Sum: 55
3
2
1
```

### examples/functions.sl

```c
func square(int n) -> int {
    return n * n;
}
for (int i = 1; i <= 5; i = i + 1) {
    print(square(i));
}
```

Output:

```text
1
4
9
16
25
```

## Error handling

### Lexical errors

```text
Lexical error at line 1, column 11: invalid character '@'
    int a = 5 @ 2;
              ^
  Suggestion: remove this character

Lexical error at line 2, column 11: malformed number '1.2.3'
    float b = 1.2.3;
              ^
  Suggestion: write numbers like 42 or 3.14

Lexical error at line 3, column 12: unterminated string
    string s = "not closed;
               ^
  Suggestion: add a closing double quote on the same line
```

### Syntax errors

```text
Syntax error at line 1, column 11: expected ';'
    int a = 10
              ^
  Suggestion: add ';'

Syntax error at line 2, column 15: expected ')', found ';'
    int b = (a + 2;
                  ^
  Suggestion: add ')'

Syntax error at line 3, column 4: expected '(', found 'a'
    if a > 1 { print(a); }
       ^
  Suggestion: add '('
```

### Semantic errors

```text
Semantic error at line 2, column 1: 'age' is already declared in this scope
    int age = 30;
    ^
  Suggestion: use a different name

Semantic error at line 3, column 15: 'name' needs string, got int
    string name = 5;
                  ^
  Suggestion: use a string value or convert with string(...)

Semantic error at line 4, column 7: 'agee' is not declared
    print(agee);
          ^
  Suggestion: did you mean 'age'?
```

## Limitations

- No arrays, `break`, `continue` or mutual recursion.
- Very deep nesting, including very long `else if` chains, is rejected.
- Recursion of around 1,000 calls ends in a runtime error.
- Common subexpressions are found only within one basic block.

## Future improvements

Arrays, `break` and `continue`, optimization across blocks, and more readable generated code.
