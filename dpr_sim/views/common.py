"""Shared dialogs for member profiles."""

from __future__ import annotations

import streamlit as st

from .. import session, ui
from ..runtime import get_member


@st.dialog("Profil anggota")
def member_dialog(member_id: int) -> None:
    member = get_member(member_id)
    if member is None:
        st.error("Anggota tidak ditemukan.")
        return
    ui.render_member_profile(member, session.get_active_session())
