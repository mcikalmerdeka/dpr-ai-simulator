"""Anggota page: searchable roster and member profiles."""

from __future__ import annotations

import streamlit as st

from ..runtime import get_commissions, get_factions, get_roster
from .common import member_dialog


def _filtered_members(roster, query: str, faction: str, commission: str, province: str):
    needle = query.strip().casefold()
    return [
        member
        for member in roster
        if (not needle or needle in member.name.casefold())
        and (faction == "Semua" or member.faction == faction)
        and (commission == "Semua" or member.commission == commission)
        and (province == "Semua" or member.province == province)
    ]


def _member_rows(members) -> list[dict]:
    return [
        {
            "Nama": member.name,
            "Fraksi": member.faction,
            "Koalisi": member.coalition,
            "Komisi": member.commission,
            "Dapil": member.dapil,
            "Provinsi": member.province,
            "Keahlian": ", ".join(member.expertise),
            "Gaya bicara": member.communication_style,
        }
        for member in members
    ]


def render() -> None:
    roster = get_roster()
    factions = get_factions()
    commissions = get_commissions()
    provinces = sorted({member.province for member in roster})

    st.markdown("### Anggota DPR")
    st.caption(
        "580 persona fiktif dengan fraksi, komisi, dapil, dan gaya bicara. "
        "Hanya komite yang dipilih yang menjadi agen LLM."
    )
    metrics = st.columns(4)
    metrics[0].metric("Kursi", len(roster))
    metrics[1].metric("Fraksi", len(factions))
    metrics[2].metric("Komisi", len(commissions))
    metrics[3].metric("Provinsi", len(provinces))

    st.bar_chart({faction.name: faction.seats for faction in factions})
    st.caption("Komposisi kursi 2024: 8 fraksi, 580 kursi.")

    filters = st.columns(4)
    query = filters[0].text_input("Cari nama", key="member_search")
    faction = filters[1].selectbox(
        "Fraksi",
        ["Semua", *[faction.name for faction in factions]],
        key="member_faction",
    )
    commission = filters[2].selectbox(
        "Komisi",
        ["Semua", *[commission.id for commission in commissions]],
        key="member_commission",
    )
    province = filters[3].selectbox(
        "Provinsi",
        ["Semua", *provinces],
        key="member_province",
    )

    members = _filtered_members(roster, query, faction, commission, province)
    st.caption(f"{len(members)} anggota sesuai filter.")
    if not members:
        st.info("Tidak ada anggota yang cocok dengan filter.")
        return

    event = st.dataframe(
        _member_rows(members),
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-row",
        key="member_table",
    )
    selected_rows = event.selection.rows if event.selection else []
    if selected_rows and 0 <= selected_rows[0] < len(members):
        selected = members[selected_rows[0]]
        st.caption(f"Terpilih: {selected.name} · {selected.faction} · {selected.commission}")
        if st.button(
            "Lihat profil",
            icon=":material/person:",
            key="member_profile_button",
        ):
            member_dialog(selected.id)
    else:
        st.caption("Pilih satu baris untuk melihat profil.")
