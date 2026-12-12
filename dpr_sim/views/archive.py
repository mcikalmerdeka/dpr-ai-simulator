"""Arsip page: completed sessions and dossier downloads."""

from __future__ import annotations

import streamlit as st

from .. import session
from ..dossier import dossier_filename, render_dossier
from ..metrics import format_duration


def _overview_rows(sessions) -> list[dict]:
    rows = []
    for council_session in sessions:
        rows.append(
            {
                "Waktu": council_session.created_at.strftime("%d %b %Y %H:%M"),
                "Agenda": council_session.agenda.title,
                "Komisi": council_session.routing.primary_commission,
                "Konsensus": (
                    council_session.decision.consensus
                    if council_session.decision
                    else "—"
                ),
                "Peserta": len(council_session.committee.participants),
                "Durasi": format_duration(council_session.metrics.duration_ms),
                "Token": council_session.metrics.total_tokens,
                "Biaya": (
                    f"${council_session.metrics.estimated_cost_usd:.6f}"
                    if council_session.metrics.estimated_cost_usd is not None
                    else "—"
                ),
            }
        )
    return rows


def _open_chamber(session_id: str) -> None:
    session.set_active_session(session_id)
    try:
        st.switch_page("app_pages/chamber.py")
    except Exception:  # noqa: BLE001 - page switching needs navigation context
        st.success("Sesi dipilih. Buka Ruang Sidang dari navigasi atas.")


def render() -> None:
    session.init_session_state()
    sessions = session.list_sessions()
    if not sessions:
        st.info(
            "Belum ada sesi. Jalankan sidang pertama dari Ruang Sidang; "
            "risalah dan dossier akan muncul di sini."
        )
        try:
            st.page_link(
                "app_pages/chamber.py",
                label="Buka Ruang Sidang",
                icon=":material/account_balance:",
            )
        except Exception:  # noqa: BLE001 - page links need navigation context
            st.caption("Buka Ruang Sidang dari navigasi atas.")
        return

    st.markdown("### Arsip sidang")
    st.dataframe(_overview_rows(sessions), hide_index=True, width="stretch")

    labels = {
        council_session.id: (
            f"{council_session.created_at:%d %b %Y %H:%M} · "
            f"{council_session.agenda.title}"
        )
        for council_session in sessions
    }
    selected_id = st.selectbox(
        "Pilih sesi",
        options=[council_session.id for council_session in sessions],
        format_func=lambda value: labels[value],
        key="archive_select",
    )
    selected = session.get_session(selected_id)
    if selected is None:
        return

    st.markdown(f"#### {selected.agenda.title}")
    status_labels = {
        "draft": "Draf",
        "running": "Berjalan",
        "complete": "Selesai",
        "error": "Gagal",
    }
    columns = st.columns(3)
    columns[0].metric("Status", status_labels.get(selected.status, selected.status))
    columns[1].metric(
        "Konsensus",
        selected.decision.consensus if selected.decision else "—",
    )
    columns[2].metric("Panggilan", selected.metrics.total_calls)
    if selected.error:
        st.error(selected.error)

    actions = st.columns(2)
    if actions[0].button(
        "Buka di Ruang Sidang",
        type="primary",
        icon=":material/open_in_new:",
        width="stretch",
    ):
        _open_chamber(selected.id)
    actions[1].download_button(
        "Unduh dossier",
        data=render_dossier(selected),
        file_name=dossier_filename(selected),
        mime="text/markdown",
        icon=":material/download:",
        width="stretch",
        key=f"archive_download_{selected.id}",
    )

    with st.expander("Pratinjau transkrip", icon=":material/article:"):
        if not selected.statements:
            st.caption("Tidak ada pernyataan.")
        for statement in selected.statements:
            member = next(
                (item for item in selected.members if item.id == statement.member_id),
                None,
            )
            name = member.name if member else f"Anggota {statement.member_id}"
            st.markdown(f"**{name}** · Putaran {statement.round} · {statement.kind}")
            st.write(statement.text)
