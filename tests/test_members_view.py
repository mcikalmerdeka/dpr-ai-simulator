"""Members page tests."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

MEMBERS = Path(__file__).resolve().parents[1] / "app_pages" / "members.py"


def test_members_renders_roster_and_filters(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(MEMBERS, default_timeout=60).run()
    assert not app.exception
    assert app.get("dataframe")
    assert any(field.label == "Cari nama" for field in app.text_input)
