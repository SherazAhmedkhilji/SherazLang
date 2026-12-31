"""Streamlit interface for the SherazLang compiler."""
from pathlib import Path

import streamlit as st

from compiler.ast_nodes import format_tree
from compiler.compiler_pipeline import compile_source, run_program

MEMBERS = ["Sheraz Ahmed", "Azib Iqbal", "Faiz Ahmad", "Huzaifa Imran"]
TEACHER = "Sir Ubaid Zaman"
PHASES = [  # name, error category that marks it as failed
    ("Lexical analysis", "Lexical"), ("Syntax analysis", "Syntax"),
    ("Semantic analysis", "Semantic"), ("Intermediate code", None),
    ("Optimization", None), ("Code generation", None),
]

STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono&family=IBM+Plex+Sans:wght@400;500;700&display=swap');
h1, h2, h3, p, label, button, .hero, .phases
  { font-family: 'IBM Plex Sans', system-ui, sans-serif; }
textarea, code, pre { font-family: 'IBM Plex Mono', monospace !important; }
.block-container { max-width: 1200px; padding-top: 3.5rem; }
.hero { background: #14213D; color: #fff; border-radius: 14px;
  padding: 28px 32px; display: flex; flex-wrap: wrap; gap: 24px;
  justify-content: space-between; align-items: center; }
.hero h1 { color: #fff; margin: 0; padding: 0; font-size: 2.3rem; }
.hero p { margin: 6px 0 0; color: #B9C6E8; }
.team { display: grid; grid-template-columns: auto auto; gap: 4px 24px; }
.team b { grid-column: 1 / -1; color: #8FA8FF; }
.team .teacher { margin-top: 8px; }
.phases { display: grid; gap: 8px; margin: 4px 0 8px;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
.phase { background: #fff; border: 1px solid #DCE3F0; padding: 10px 12px;
  border-top: 4px solid #C3CDE3; border-radius: 8px; font-size: .88rem; }
.phase small { display: block; color: #5B6785; }
.phase.done { border-top-color: #1E8E5A; }
.phase.failed { border-top-color: #C93C37; background: #FDF1F0; }
textarea { font-size: .92rem !important; line-height: 1.55 !important; }
.stButton button, .stDownloadButton button
  { border-radius: 8px; min-height: 2.8rem; }
</style>
"""

SAMPLE = """func factorial(int n) -> int {
    if (n <= 1) { return 1; }
    return n * factorial(n - 1);
}

int n = int(input("Enter a number: "));
print("Factorial:", factorial(n));
"""


def load_upload() -> None:
    """Copy an uploaded .sl file into the editor."""
    upload = st.session_state.upload
    if upload is None:
        return
    try:
        st.session_state.source = upload.getvalue().decode("utf-8-sig")
        st.session_state.name = Path(upload.name).stem
    except UnicodeDecodeError:
        st.toast("The file is not valid UTF-8 text.")


def header() -> str:
    names = "".join(f"<span>{name}</span>" for name in MEMBERS)
    return (
        '<div class="hero"><div><h1>SherazLang Compiler</h1>'
        "<p>Compiler Construction Project</p></div>"
        f'<div class="team"><b>Members</b>{names}'
        f'<b class="teacher">Teacher</b><span>{TEACHER}</span></div></div>')


def pipeline(result=None) -> str:
    """The six phases, marked done or failed after compiling."""
    failed = {error.category for error in result.errors} if result else set()
    cards, stopped = [], result is None
    for number, (name, category) in enumerate(PHASES, start=1):
        if stopped:
            state, text = "", "Waiting"
        elif category in failed:
            state, text, stopped = "failed", "Failed", True
        elif not result.ok and category is None:
            state, text = "", "Not run"
        else:
            state, text = "done", "Passed"
        cards.append(f'<div class="phase {state}">{number}. {name}'
                     f"<small>{text}</small></div>")
    return f'<div class="phases">{"".join(cards)}</div>'


def show_errors(result) -> None:
    if result.ok:
        st.success("Compiled successfully.")
        return
    st.error(f"{len(result.errors)} error(s) found")
    for error in result.errors:
        st.code(error.format(), language=None)


def show_stages(result) -> None:
    tabs = st.tabs(["Tokens", "AST", "Symbol table", "Intermediate code",
                    "Optimized code", "Python code"])
    missing = "Not produced, because an earlier phase failed."
    with tabs[0]:
        st.dataframe(
            [{"Line": t.line, "Column": t.column, "Type": t.type.name,
              "Lexeme": t.lexeme} for t in result.tokens],
            hide_index=True)
    texts = [
        result.tree and format_tree(result.tree),
        None,  # the symbol table is shown as a table below
        result.ir and result.ir.format(),
        result.optimized and result.optimized.format(),
        result.python_code,
    ]
    for index, (tab, text) in enumerate(zip(tabs[1:], texts), start=1):
        with tab:
            if index == 2 and result.symbols and not result.errors:
                st.dataframe(
                    [{"Name": s.name, "Kind": s.kind, "Type": s.type_name,
                      "Scope": s.scope, "Line": s.line,
                      "Parameters": ", ".join(s.param_types)}
                     for s in result.symbols.all_symbols],
                    hide_index=True)
            elif text:
                st.code(text, language="python" if index == 5 else None)
            else:
                st.info(missing)


def main() -> None:
    st.set_page_config(page_title="SherazLang Compiler", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(header(), unsafe_allow_html=True)
    st.session_state.setdefault("source", SAMPLE)
    st.session_state.setdefault("name", "program")
    phases = st.empty()

    editor, side = st.columns([3, 2], gap="large")
    with editor:
        st.text_area("Source code", key="source", height=340)
    with side:
        st.file_uploader("Upload a .sl file", type=["sl"], key="upload",
                         on_change=load_upload)
        stdin = st.text_area(
            "Program input (one line for each input() call)", key="stdin")
        left, right = st.columns(2)
        compile_clicked = left.button("Compile", width="stretch")
        run_clicked = right.button("Run", type="primary", width="stretch")

    source = st.session_state.source
    if compile_clicked or run_clicked:
        result = compile_source(source)
        output = None
        if run_clicked and result.ok:
            output = run_program(result.python_code, stdin)
        st.session_state.last = (source, result, output)

    last = st.session_state.get("last")
    current = last and last[0] == source  # hide results for edited code
    phases.markdown(pipeline(last[1] if current else None),
                    unsafe_allow_html=True)
    if not current:
        return
    _, result, output = last

    show_errors(result)
    if output:
        st.subheader("Program output")
        st.code(output.stdout or "(no output)", language=None)
        if output.stderr:
            st.error(output.stderr)
    if result.ok:
        st.download_button(
            "Download Python file", result.python_code,
            file_name=f"{st.session_state.name}.py", mime="text/x-python")
    show_stages(result)


main()
