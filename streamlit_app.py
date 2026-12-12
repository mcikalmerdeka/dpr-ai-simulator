"""Ruang Sidang AI — Streamlit composition root."""

from __future__ import annotations

import streamlit as st

from dpr_sim import session
from dpr_sim.config import (
    APP_TAGLINE,
    APP_TITLE,
    SESSION_ONLY_NOTE,
    SYNTHETIC_DISCLAIMER,
    get_api_key,
)
from dpr_sim.models import EFFORT_LEVELS, MODEL_LABEL

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=":material/account_balance:",
    layout="wide",
)

session.init_session_state()


@st.dialog("Reset semua sesi")
def confirm_reset() -> None:
    st.warning(
        "Ini menghapus semua sesi, transkrip, dan pengaturan di browser ini. "
        "Roster dan tema tidak terpengaruh."
    )
    columns = st.columns(2)
    if columns[0].button("Reset semua", type="primary", width="stretch"):
        session.reset_all()
        st.rerun()
    if columns[1].button("Batal", width="stretch"):
        st.rerun()


def _sidebar() -> None:
    settings = session.get_settings()
    running = session.is_running()
    with st.sidebar:
        st.markdown(f"## {APP_TITLE}")
        st.caption(APP_TAGLINE)
        st.badge(
            f"{MODEL_LABEL} · {settings.effort}",
            icon=":material/model_training:",
            color="blue",
        )
        if get_api_key():
            st.badge("API key siap", icon=":material/key:", color="green")
        else:
            st.badge("API key belum diatur", icon=":material/key_off:", color="orange")
        st.caption(SYNTHETIC_DISCLAIMER)

        st.markdown("**Pengaturan sidang**")
        st.session_state.setdefault("sidebar_effort", settings.effort)
        effort = st.segmented_control(
            "Effort penalaran",
            EFFORT_LEVELS,
            key="sidebar_effort",
            required=True,
            disabled=running,
            help="Effort lebih tinggi lebih lambat dan lebih mahal.",
        )
        st.session_state.setdefault("sidebar_participants", settings.participants)
        participants = st.slider(
            "Peserta",
            min_value=6,
            max_value=12,
            key="sidebar_participants",
            disabled=running,
            help="Termasuk ketua komisi.",
        )
        st.session_state.setdefault("sidebar_rounds", settings.rounds)
        rounds = st.segmented_control(
            "Putaran debat",
            (1, 2),
            key="sidebar_rounds",
            required=True,
            disabled=running,
        )
        session.update_settings(
            effort=effort or settings.effort,
            participants=participants,
            rounds=rounds or settings.rounds,
        )
        st.caption(SESSION_ONLY_NOTE)
        if st.button(
            "Reset semua sesi",
            icon=":material/restart_alt:",
            width="stretch",
            disabled=running,
        ):
            confirm_reset()


def _header() -> None:
    st.title(APP_TITLE)
    st.caption(APP_TAGLINE)


_sidebar()
_header()

pages = [
    st.Page(
        "app_pages/chamber.py",
        title="Ruang Sidang",
        icon=":material/account_balance:",
        default=True,
    ),
    st.Page("app_pages/archive.py", title="Arsip", icon=":material/history:"),
    st.Page("app_pages/members.py", title="Anggota", icon=":material/groups:"),
    st.Page("app_pages/method.py", title="Metodologi", icon=":material/route:"),
]
page = st.navigation(pages, position="top")
page.run()
