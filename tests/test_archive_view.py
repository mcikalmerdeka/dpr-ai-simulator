"""Archive page tests."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from dpr_sim import session
from dpr_sim.session import SessionSettings
from tests.factories import fake_council_session

ARCHIVE = Path(__file__).resolve().parents[1] / "app_pages" / "archive.py"


def test_archive_empty_state(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(ARCHIVE, default_timeout=60).run()
    assert not app.exception
    assert any("Belum ada" in info.value for info in app.info)


def test_archive_seeded_session_renders(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    council_session = fake_council_session()
    app = AppTest.from_file(ARCHIVE, default_timeout=60)
    app.session_state[session.SESSIONS] = {council_session.id: council_session}
    app.session_state[session.ACTIVE_SESSION] = council_session.id
    app.session_state[session.SETTINGS] = SessionSettings().model_dump()
    app.run()
    assert not app.exception
    assert any("Buka di Ruang Sidang" in button.label for button in app.button)
