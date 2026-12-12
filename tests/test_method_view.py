"""Method page smoke test."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_method_view_renders():
    app = AppTest.from_file(
        Path(__file__).parent / "pages" / "method_app.py",
        default_timeout=60,
    ).run()
    assert not app.exception
    assert any("580 kursi" in markdown.value for markdown in app.markdown)
