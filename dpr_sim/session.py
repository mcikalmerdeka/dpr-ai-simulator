"""Streamlit session state for sessions, settings, and selections."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

import streamlit as st
from pydantic import BaseModel, Field, field_validator

from .config import (
    DEFAULT_HUMAN_DAYS,
    DEFAULT_HUMAN_HEARING_HOURS,
    DEFAULT_HUMAN_STAFF,
    DEFAULT_PARTICIPANTS,
    DEFAULT_ROUNDS,
    MAX_PARTICIPANTS,
    MIN_PARTICIPANTS,
)
from .domain import Agenda, CouncilSession
from .models import DEFAULT_EFFORT, EFFORT_LEVELS

SESSIONS = "sessions"
ACTIVE_SESSION = "active_session"
SELECTED_MEMBER = "selected_member"
FOCUS_MEMBER = "focus_member"
SETTINGS = "settings"
IS_RUNNING = "is_running"
PENDING_AGENDA = "pending_agenda"
RUN_STARTED = "run_started"
DRAFT_SESSION = "draft_session"

_APP_KEYS = (
    SESSIONS,
    ACTIVE_SESSION,
    SELECTED_MEMBER,
    FOCUS_MEMBER,
    SETTINGS,
    IS_RUNNING,
    PENDING_AGENDA,
    RUN_STARTED,
    DRAFT_SESSION,
)


class SessionSettings(BaseModel):
    """User-facing simulation settings."""

    effort: str = DEFAULT_EFFORT
    participants: int = Field(
        default=DEFAULT_PARTICIPANTS, ge=MIN_PARTICIPANTS, le=MAX_PARTICIPANTS
    )
    rounds: int = Field(default=DEFAULT_ROUNDS, ge=1, le=2)
    selection_seed: int | None = None
    human_hearing_hours: float = Field(default=DEFAULT_HUMAN_HEARING_HOURS, ge=0)
    human_staff: int = Field(default=DEFAULT_HUMAN_STAFF, ge=0)
    human_days: int = Field(default=DEFAULT_HUMAN_DAYS, ge=0)

    @field_validator("effort")
    @classmethod
    def _known_effort(cls, value: str) -> str:
        if value not in EFFORT_LEVELS:
            raise ValueError(f"Effort must be one of: {', '.join(EFFORT_LEVELS)}")
        return value


def default_state() -> dict[str, Any]:
    return {
        SESSIONS: {},
        ACTIVE_SESSION: None,
        SELECTED_MEMBER: None,
        FOCUS_MEMBER: None,
        SETTINGS: SessionSettings().model_dump(),
        IS_RUNNING: False,
        PENDING_AGENDA: None,
        RUN_STARTED: False,
        DRAFT_SESSION: None,
    }


def init_state(state: MutableMapping[str, Any]) -> None:
    """Apply defaults without overwriting existing values."""
    for key, value in default_state().items():
        state.setdefault(key, value)


def init_session_state() -> None:
    init_state(st.session_state)


def reset_state(state: MutableMapping[str, Any]) -> None:
    """Clear every app-owned key and reapply defaults."""
    for key in _APP_KEYS:
        state.pop(key, None)
    init_state(state)


def reset_all() -> None:
    st.session_state.clear()
    init_session_state()


def get_sessions() -> dict[str, CouncilSession]:
    init_session_state()
    return st.session_state[SESSIONS]


def list_sessions() -> list[CouncilSession]:
    return sorted(
        get_sessions().values(),
        key=lambda session: session.created_at,
        reverse=True,
    )


def add_session(session: CouncilSession) -> None:
    sessions = get_sessions()
    sessions[session.id] = session
    st.session_state[ACTIVE_SESSION] = session.id


def get_session(session_id: str | None) -> CouncilSession | None:
    if not session_id:
        return None
    return get_sessions().get(session_id)


def get_active_session() -> CouncilSession | None:
    return get_session(st.session_state.get(ACTIVE_SESSION))


def set_active_session(session_id: str) -> None:
    if session_id in get_sessions():
        st.session_state[ACTIVE_SESSION] = session_id


def clear_active_session() -> None:
    st.session_state[ACTIVE_SESSION] = None


def set_pending_agenda(agenda: Agenda) -> None:
    st.session_state[PENDING_AGENDA] = agenda


def get_pending_agenda() -> Agenda | None:
    return st.session_state.get(PENDING_AGENDA)


def clear_pending_agenda() -> None:
    st.session_state[PENDING_AGENDA] = None


def set_run_started(value: bool) -> None:
    st.session_state[RUN_STARTED] = bool(value)


def is_run_started() -> bool:
    return bool(st.session_state.get(RUN_STARTED, False))


def set_draft_session(council_session: CouncilSession | None) -> None:
    st.session_state[DRAFT_SESSION] = council_session


def get_draft_session() -> CouncilSession | None:
    return st.session_state.get(DRAFT_SESSION)


def clear_draft_session() -> None:
    st.session_state[DRAFT_SESSION] = None


def get_selected_member_id() -> int | None:
    return st.session_state.get(SELECTED_MEMBER)


def set_selected_member_id(member_id: int | None) -> None:
    st.session_state[SELECTED_MEMBER] = member_id


def get_focus_member_id() -> int | None:
    return st.session_state.get(FOCUS_MEMBER)


def set_focus_member_id(member_id: int | None) -> None:
    st.session_state[FOCUS_MEMBER] = member_id


def get_settings() -> SessionSettings:
    init_session_state()
    return SessionSettings(**st.session_state[SETTINGS])


def update_settings(**kwargs: Any) -> SessionSettings:
    current = get_settings().model_dump()
    current.update(kwargs)
    settings = SessionSettings(**current)
    st.session_state[SETTINGS] = settings.model_dump()
    return settings


def set_running(value: bool) -> None:
    st.session_state[IS_RUNNING] = bool(value)


def is_running() -> bool:
    return bool(st.session_state.get(IS_RUNNING, False))
