"""App boot and navigation smoke tests."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_app_boots_without_exception(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    assert app.title[0].value == "Ruang Sidang AI"
    assert app.sidebar


def test_navigation_to_method(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.switch_page("app_pages/method.py").run()
    assert not app.exception
