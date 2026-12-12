"""Shared native-Streamlit presentation helpers."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from .domain import (
    Absorption,
    CouncilSession,
    Decision,
    Faction,
    FollowUp,
    Member,
    Statement,
    Verification,
)
from .metrics import format_duration

_FACTION_BADGE_COLORS = {
    "PDI-P": "red",
    "Golkar": "yellow",
    "Gerindra": "orange",
    "NasDem": "blue",
    "PKB": "green",
    "PKS": "violet",
    "PAN": "gray",
    "Demokrat": "primary",
}

_STANCE_COLORS = {
    "Mendukung": "green",
    "Mengkritisi": "orange",
    "Menolak": "red",
    "Netral": "gray",
}

_RELEVANCE_COLORS = {"Tinggi": "green", "Sedang": "orange", "Rendah": "gray"}

_CONSENSUS_COLORS = {
    "Bulat": "green",
    "Mayoritas": "blue",
    "Terbelah": "orange",
    "Deadlock": "red",
}


def initials(name: str) -> str:
    parts = [part for part in name.split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[1][0]).upper()


def stance_counts(absorptions: list[Absorption]) -> dict[str, int]:
    counts = {"Mendukung": 0, "Mengkritisi": 0, "Menolak": 0, "Netral": 0}
    for absorption in absorptions:
        if absorption.error is None and absorption.stance in counts:
            counts[absorption.stance] += 1
    return counts


def faction_badge(faction: Faction | str) -> None:
    name = faction.name if isinstance(faction, Faction) else str(faction)
    st.badge(name, color=_FACTION_BADGE_COLORS.get(name, "gray"))


def coalition_badge(member: Member) -> None:
    color = "blue" if member.coalition == "Pemerintah" else "orange"
    st.badge(member.coalition, color=color)


def render_faction_legend(factions: list[Faction]) -> None:
    with st.container(horizontal=True):
        for faction in factions:
            st.badge(f"{faction.name} · {faction.seats}", color=_FACTION_BADGE_COLORS.get(faction.name, "gray"))


def render_member_profile(
    member: Member,
    council_session: CouncilSession | None = None,
) -> None:
    st.badge(initials(member.name), color="gray")
    st.markdown(f"### {member.name}")
    with st.container(horizontal=True):
        faction_badge(member.faction)
        coalition_badge(member)
        st.badge(member.role, color="gray")
        st.badge(member.commission, color="gray")
    st.caption(
        f"{member.dapil}, {member.province} · usia {member.age} · {member.education}"
    )
    st.markdown(f"**Karier:** {member.prior_career}")
    st.markdown(f"**Keahlian:** {', '.join(member.expertise)}")
    st.markdown(f"**Gaya bicara:** {member.communication_style}")
    st.markdown(f"**Isu utama:** {member.signature_issue}")

    if council_session is None:
        return

    participant = next(
        (
            item
            for item in council_session.committee.participants
            if item.member_id == member.id
        ),
        None,
    )
    if participant:
        st.caption(f"Alasan terpilih: {participant.selection_reason}")

    failed = next(
        (
            item
            for item in council_session.absorptions
            if item.member_id == member.id and item.error
        ),
        None,
    )
    if failed:
        st.badge("Tidak hadir", icon=":material/person_off:", color="red")
        st.caption(f"Alasan: {failed.error}")

    absorption = next(
        (
            item
            for item in council_session.absorptions
            if item.member_id == member.id and item.error is None
        ),
        None,
    )
    if absorption:
        st.markdown("#### Pandangan awal")
        with st.container(horizontal=True):
            st.badge(
                f"Relevansi {absorption.relevance}",
                color=_RELEVANCE_COLORS.get(absorption.relevance, "gray"),
            )
            st.badge(
                absorption.stance,
                color=_STANCE_COLORS.get(absorption.stance, "gray"),
            )
        st.write(absorption.constituency_impact)
        for point in absorption.key_points:
            st.markdown(f"- {point}")
        if absorption.critical_question:
            st.caption(f"Pertanyaan kritis: {absorption.critical_question}")

    statements = [
        statement
        for statement in council_session.statements
        if statement.member_id == member.id
    ]
    if statements:
        st.markdown("#### Pernyataan di sidang")
        for index, statement in enumerate(statements, start=1):
            with st.container(border=True):
                st.caption(f"Putaran {statement.round} · {statement.kind}")
                st.write(statement.text)
                if statement.responds_to:
                    target = next(
                        (
                            item
                            for item in council_session.members
                            if item.id == statement.responds_to
                        ),
                        None,
                    )
                    if target:
                        st.caption(f"Menanggapi {target.name}")


def render_statement(
    statement: Statement,
    member: Member,
    *,
    key_prefix: str,
    on_profile: Callable[[int], None] | None = None,
    on_focus: Callable[[int], None] | None = None,
    responds_to_name: str | None = None,
) -> None:
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{member.name}**")
            faction_badge(member.faction)
            st.badge(statement.kind, color="gray")
        if statement.responds_to:
            label = responds_to_name or f"anggota #{statement.responds_to}"
            st.caption(f"Menanggapi {label}")
        st.write(statement.text)
        if on_profile or on_focus:
            with st.container(horizontal=True):
                if on_profile and st.button(
                    "Profil",
                    key=f"{key_prefix}_profile",
                    icon=":material/person:",
                ):
                    on_profile(member.id)
                    st.rerun()
                if on_focus and st.button(
                    "Sorot kursi",
                    key=f"{key_prefix}_focus",
                    icon=":material/center_focus_strong:",
                ):
                    on_focus(member.id)
                    st.rerun()


def consensus_badge(consensus: str) -> None:
    st.badge(consensus, color=_CONSENSUS_COLORS.get(consensus, "gray"))


def render_decision(decision: Decision) -> None:
    with st.container(horizontal=True, vertical_alignment="center"):
        consensus_badge(decision.consensus)
        st.caption("Tingkat konsensus komisi")
    st.caption(f"Dasar konsensus: {decision.consensus_basis}")
    st.write(decision.summary)
    st.markdown("**Poin yang disepakati**")
    for item in decision.agreed_points:
        st.markdown(f"- {item}")
    st.markdown("**Isu yang belum selesai**")
    for item in decision.unresolved_issues or ["Tidak ada"]:
        st.markdown(f"- {item}")
    if decision.minority_notes:
        st.caption(f"Catatan minoritas: {decision.minority_notes}")
    if decision.faction_positions:
        st.dataframe(
            [
                {"Fraksi": faction, "Posisi": position}
                for faction, position in decision.faction_positions.items()
            ],
            hide_index=True,
            width="stretch",
        )


def render_followup(follow_up: FollowUp) -> None:
    with st.container(horizontal=True):
        st.metric("Mekanisme", follow_up.mechanism or "—")
        st.metric("Timeline", follow_up.timeline or "—")
    st.markdown("**Langkah tindak lanjut**")
    for item in follow_up.steps:
        st.markdown(f"- {item}")
    st.markdown("**Indikator keberhasilan**")
    for item in follow_up.success_indicators:
        st.markdown(f"- {item}")
    st.markdown(f"**Rentang anggaran:** {follow_up.budget_range}")
    st.caption("Asumsi anggaran")
    for item in follow_up.budget_assumptions:
        st.markdown(f"- {item}")
    st.markdown("**Sumber dana**")
    for item in follow_up.funding_sources:
        st.markdown(f"- {item}")
    st.markdown("**Pihak yang dilibatkan**")
    for item in follow_up.stakeholders:
        st.markdown(f"- {item}")
    st.markdown("**Risiko**")
    for item in follow_up.risks:
        st.markdown(f"- {item}")
    st.caption(follow_up.disclaimer)


def render_verification(verification: Verification) -> None:
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge(
            "Keputusan grounded"
            if verification.decision_grounded
            else "Keputusan belum grounded",
            color="green" if verification.decision_grounded else "orange",
        )
        st.badge(
            "Tindak lanjut wajar"
            if verification.follow_up_appropriate
            else "Tindak lanjut perlu diperiksa",
            color="green" if verification.follow_up_appropriate else "orange",
        )
        st.metric("Keyakinan", f"{verification.confidence:.0%}")
    if verification.unsupported_claims:
        st.markdown("**Klaim tidak didukung**")
        for item in verification.unsupported_claims:
            st.markdown(f"- {item}")
    if verification.issues:
        st.markdown("**Masalah konsistensi**")
        for item in verification.issues:
            st.markdown(f"- {item}")
    if verification.notes:
        st.caption(verification.notes)


def render_metrics(session: CouncilSession) -> None:
    metrics = session.metrics
    st.dataframe(
        [
            {
                "Tahap": stage.stage,
                "Panggilan": stage.calls,
                "Prompt": stage.prompt_tokens,
                "Completion": stage.completion_tokens,
                "Total token": stage.total_tokens,
                "Durasi": format_duration(stage.duration_ms),
            }
            for stage in metrics.stages
        ],
        hide_index=True,
        width="stretch",
    )
    columns = st.columns(4)
    columns[0].metric("Panggilan", metrics.total_calls)
    columns[1].metric("Total token", f"{metrics.total_tokens:,}")
    columns[2].metric("Durasi", format_duration(metrics.duration_ms))
    columns[3].metric(
        "Estimasi biaya",
        f"${metrics.estimated_cost_usd:.6f}"
        if metrics.estimated_cost_usd is not None
        else "Belum dikonfigurasi",
    )
    if metrics.estimated_cost_usd is None:
        st.caption(
            "Estimasi USD tidak tersedia. Tarif standar GPT-6 Luna: $0.10 input / "
            "$0.50 output per 1M token."
        )
    else:
        st.caption(
            "Tarif standar GPT-6 Luna: $0.10 input / $0.50 output per 1M token "
            "(konteks <272K). [Sumber](https://developers.openai.com/api/docs/models/gpt-6-luna). "
            "Override dengan `OPENAI_PRICE_INPUT_PER_1M` dan "
            "`OPENAI_PRICE_OUTPUT_PER_1M`."
        )
