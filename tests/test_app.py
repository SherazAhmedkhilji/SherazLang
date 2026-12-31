"""Tests that drive the Streamlit interface without a browser."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def use(source, button, stdin=""):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_area(key="source").set_value(source)
    app.text_area(key="stdin").set_value(stdin)
    next(b for b in app.button if b.label == button).click()
    app.run()
    assert not app.exception
    return app


def test_run_with_input():
    app = use("print(int(input()) * 2);", "Run", "21")
    assert "42" in [block.value for block in app.code]


def test_compile_shows_all_stages():
    app = use("print(1);", "Compile")
    assert app.success and len(app.tabs) == 6


def test_errors_are_shown():
    app = use("print(x);", "Compile")
    assert "1 error(s)" in app.error[0].value
    assert any("not declared" in block.value for block in app.code)


def test_editing_hides_old_results():
    app = use("print(1);", "Compile")
    app.text_area(key="source").set_value("print(2);").run()
    assert not app.success
