"""Chamber live-run and results rendering tests."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from dpr_sim import session
from dpr_sim.domain import Agenda, PipelineEvent
from dpr_sim.session import SessionSettings
from tests.factories import fake_council_session

CHAMBER = Path(__file__).resolve().parents[1] / "app_pages" / "chamber.py"


def test_seeded_results_render(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    council_session = fake_council_session()
    app = AppTest.from_file(CHAMBER, default_timeout=60)
    app.session_state[session.SESSIONS] = {council_session.id: council_session}
    app.session_state[session.ACTIVE_SESSION] = council_session.id
    app.session_state[session.SETTINGS] = SessionSettings().model_dump()
    app.run()
    assert not app.exception
    assert any("Sidang baru" in button.label for button in app.button)
    assert any("Sebaran sikap" in markdown.value for markdown in app.markdown)


def test_profile_button_opens_in_one_click(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    council_session = fake_council_session()
    app = AppTest.from_file(CHAMBER, default_timeout=60)
    app.session_state[session.SESSIONS] = {council_session.id: council_session}
    app.session_state[session.ACTIVE_SESSION] = council_session.id
    app.session_state[session.SETTINGS] = SessionSettings().model_dump()
    app.run()
    profile = next(button for button in app.button if button.label == "Profil")
    profile.click().run()
    assert not app.exception
    assert app.session_state[session.SELECTED_MEMBER] is None
    assert any("Sari Setiawan" in markdown.value for markdown in app.markdown)


def test_missing_verification_surfaces_warning(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    council_session = fake_council_session()
    council_session.verification = None
    council_session.status = "error"
    council_session.error = "verify failed"
    app = AppTest.from_file(CHAMBER, default_timeout=60)
    app.session_state[session.SESSIONS] = {council_session.id: council_session}
    app.session_state[session.ACTIVE_SESSION] = council_session.id
    app.session_state[session.SETTINGS] = SessionSettings().model_dump()
    app.run()
    assert not app.exception
    assert any("Verifikasi tidak tersedia" in warning.value for warning in app.warning)


def test_agenda_over_limit_shows_error(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    app = AppTest.from_file(CHAMBER, default_timeout=60)
    app.session_state["agenda_content"] = "x" * 6001
    app.session_state["agenda_category"] = "Infrastruktur"
    app.session_state["agenda_province"] = "DKI Jakarta"
    app.session_state["agenda_priority"] = "Tinggi"
    app.session_state[session.SETTINGS] = SessionSettings().model_dump()
    app.run()
    assert not app.exception
    assert any("maksimal" in error.value.lower() for error in app.error)


def test_interrupted_run_does_not_restart_pipeline(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    import dpr_sim.views.chamber as chamber_view

    calls = {"count": 0}

    def should_not_run(*args, **kwargs):
        calls["count"] += 1
        yield  # pragma: no cover - only reached if the guard fails

    monkeypatch.setattr(chamber_view, "run_session", should_not_run)
    agenda = Agenda(
        content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
        category="Infrastruktur",
        province="DKI Jakarta",
    )
    draft = fake_council_session()
    draft.status = "running"
    app = AppTest.from_file(CHAMBER, default_timeout=60)
    app.session_state[session.PENDING_AGENDA] = agenda
    app.session_state[session.IS_RUNNING] = True
    app.session_state[session.RUN_STARTED] = True
    app.session_state[session.DRAFT_SESSION] = draft
    app.session_state[session.SETTINGS] = SessionSettings().model_dump()
    app.run()
    assert not app.exception
    assert calls["count"] == 0
    assert any(
        "Sidang sebelumnya terputus" in warning.value for warning in app.warning
    )


def test_fake_pipeline_completes_and_stores_session(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    import dpr_sim.views.chamber as chamber_view

    council_session = fake_council_session()

    def fake_run_session(agenda, config, *, roster=None, llm_factory=None):
        yield PipelineEvent(
            type="session_started",
            stage="bam",
            data={"session": council_session},
        )
        yield PipelineEvent(
            type="session_completed",
            stage="done",
            data={"session": council_session},
        )

    monkeypatch.setattr(chamber_view, "run_session", fake_run_session)
    agenda = Agenda(
        content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
        category="Infrastruktur",
        province="DKI Jakarta",
    )
    app = AppTest.from_file(CHAMBER, default_timeout=60)
    app.session_state[session.PENDING_AGENDA] = agenda
    app.session_state[session.IS_RUNNING] = True
    app.session_state[session.SETTINGS] = SessionSettings(
        participants=6, rounds=1
    ).model_dump()
    app.run()
    assert not app.exception
    stored = app.session_state[session.SESSIONS]
    assert council_session.id in stored
    assert app.session_state[session.ACTIVE_SESSION] == council_session.id
