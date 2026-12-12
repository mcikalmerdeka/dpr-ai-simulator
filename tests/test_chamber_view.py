"""Chamber page smoke tests."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

CHAMBER = Path(__file__).resolve().parents[1] / "app_pages" / "chamber.py"


def test_chamber_empty_state_renders(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(CHAMBER, default_timeout=60).run()
    assert not app.exception
    assert any("Panggil Sidang" in button.label for button in app.button)


def test_missing_key_shows_setup_guidance(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = AppTest.from_file(CHAMBER, default_timeout=60).run()
    assert not app.exception
    assert any("OPENAI_API_KEY" in warning.value for warning in app.warning)


def test_example_fills_agenda(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(CHAMBER, default_timeout=60).run()
    example = next(
        button for button in app.button if "Banjir rob Jakarta Utara" in button.label
    )
    example.click().run()
    assert not app.exception
    assert any(
        "Banjir rob" in text_area.value for text_area in app.text_area
    )
