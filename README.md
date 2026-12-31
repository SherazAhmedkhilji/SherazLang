# SherazLang

A compiler for a small statically typed language, written in Python 3.10+.

Status: all six phases, command line and web interface.

    pip install -r requirements.txt
    python -m pytest
    python -m streamlit run app.py             # web interface
    python main.py examples/hello.sl --ast      # AST
    python main.py examples/hello.sl --tokens   # tokens
    python main.py examples/factorial.sl --run  # compile and run
