"""Session-state defaults and reset tests."""

from __future__ import annotations

from dpr_sim.session import SessionSettings, init_state, reset_state


def test_init_state_sets_defaults():
    state = {}
    init_state(state)
    settings = SessionSettings(**state["settings"])
    assert settings.participants == 9
    assert settings.rounds == 2
    assert settings.effort == "Medium"
    assert state["sessions"] == {}
    assert state["active_session"] is None


def test_reset_clears_sessions():
    state = {}
    init_state(state)
    state["sessions"]["x"] = object()
    state["active_session"] = "x"
    reset_state(state)
    assert state["sessions"] == {}
    assert state["active_session"] is None
    assert state["settings"]["participants"] == 9
