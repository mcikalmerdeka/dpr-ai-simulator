"""Ruang Sidang page: chamber, agenda intake, live run, and results."""

from __future__ import annotations

import json

import streamlit as st

from .. import session, ui
from ..chamber import render_chamber
from ..commissions import CATEGORY_OPTIONS
from ..config import DATA_DIR, MAX_AGENDA_CHARS, get_api_key
from ..domain import Agenda, CouncilSession
from ..dossier import dossier_filename, render_dossier
from ..metrics import format_duration, human_baseline_summary
from ..pipeline import PipelineConfig, run_session
from ..roster import load_provinces
from ..runtime import get_factions, get_member, get_roster
from ..selection import build_routing, estimate_calls, select_committee
from .common import member_dialog

_STAGE_PROGRESS = {
    "absorb": 0.15,
    "compile": 0.30,
    "chair_open": 0.40,
    "round_1": 0.50,
    "debate": 0.65,
    "chair_close": 0.75,
    "decision": 0.85,
    "follow_up": 0.92,
    "verify": 1.0,
}


@st.cache_data
def _examples() -> list[dict]:
    return json.loads((DATA_DIR / "examples.json").read_text(encoding="utf-8"))


def _province_names() -> list[str]:
    return [province.name for province in load_provinces()]


def _set_profile(member_id: int) -> None:
    session.set_selected_member_id(member_id)


def _set_focus(member_id: int) -> None:
    session.set_focus_member_id(member_id)


def _open_selected_member() -> None:
    selected = session.get_selected_member_id()
    if selected is not None:
        session.set_selected_member_id(None)
        member_dialog(selected)


def _agenda_from_state() -> tuple[Agenda | None, str | None]:
    content = str(st.session_state.get("agenda_content", "")).strip()
    if not content:
        return None, None
    if len(content) < 20:
        return None, "Aspirasi minimal 20 karakter."
    if len(content) > MAX_AGENDA_CHARS:
        return None, f"Aspirasi maksimal {MAX_AGENDA_CHARS:,} karakter."
    try:
        return (
            Agenda(
                content=content,
                category=str(
                    st.session_state.get("agenda_category", CATEGORY_OPTIONS[0])
                ),
                province=str(st.session_state.get("agenda_province", "DKI Jakarta")),
                priority=str(st.session_state.get("agenda_priority", "Tinggi")),
            ),
            None,
        )
    except Exception as exc:  # noqa: BLE001 - invalid widget combination
        return None, f"Agenda tidak valid: {exc}"


def _apply_example(example: dict) -> None:
    st.session_state["agenda_content"] = example["content"]
    st.session_state["agenda_category"] = example["category"]
    st.session_state["agenda_province"] = example["province"]
    st.session_state["agenda_priority"] = example["priority"]
    st.rerun()


def _init_agenda_widgets() -> None:
    st.session_state.setdefault("agenda_content", "")
    st.session_state.setdefault("agenda_category", "Infrastruktur")
    st.session_state.setdefault("agenda_province", "DKI Jakarta")
    st.session_state.setdefault("agenda_priority", "Tinggi")


def _render_examples() -> None:
    if str(st.session_state.get("agenda_content", "")).strip():
        return
    st.caption("Contoh aspirasi")
    columns = st.columns(2)
    for index, example in enumerate(_examples()[:4]):
        with columns[index % 2]:
            if st.button(
                example["title"],
                key=f"example_{example['id']}",
                width="stretch",
            ):
                _apply_example(example)


def _render_committee_preview(committee, settings) -> None:
    rows = []
    for participant in committee.participants:
        member = get_member(participant.member_id)
        if member is None:
            continue
        rows.append(
            {
                "Nama": member.name,
                "Fraksi": member.faction,
                "Komisi": member.commission,
                "Peran": "Ketua" if participant.is_chair else "Anggota",
                "Alasan": participant.selection_reason,
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption(
        f"{len(committee.participants)} peserta · "
        f"{estimate_calls(settings.participants, settings.rounds)} panggilan model"
    )


def _render_agenda_card(roster) -> None:
    settings = session.get_settings()
    _init_agenda_widgets()
    st.markdown("#### Agenda sidang")
    _render_examples()

    st.text_area(
        "Aspirasi rakyat",
        key="agenda_content",
        height=170,
        max_chars=MAX_AGENDA_CHARS,
        placeholder="Tulis aspirasi warga: lokasi, data, dampak, dan usulan solusi...",
    )
    columns = st.columns(2)
    with columns[0]:
        st.selectbox("Kategori", CATEGORY_OPTIONS, key="agenda_category")
    with columns[1]:
        st.selectbox("Provinsi sumber", _province_names(), key="agenda_province")
    st.segmented_control(
        "Prioritas",
        ("Tinggi", "Sedang", "Rendah"),
        key="agenda_priority",
        required=True,
    )

    agenda, agenda_error = _agenda_from_state()
    if agenda_error:
        st.error(agenda_error)
    if agenda is None:
        st.caption("Masukkan aspirasi minimal 20 karakter untuk melihat pratinjau.")
    else:
        routing = build_routing(agenda)
        committee = select_committee(
            roster,
            agenda,
            settings.participants,
            settings.selection_seed,
        )
        with st.container(border=True):
            st.caption("Routing BAM")
            secondary = (
                f" + {routing.secondary_commission}"
                if routing.secondary_commission
                else ""
            )
            st.markdown(f"**{routing.primary_commission}{secondary}**")
            st.caption(routing.rationale)
            _render_committee_preview(committee, settings)
        st.button(
            "Pilih ulang komite",
            key="reseed_committee",
            icon=":material/refresh:",
            width="stretch",
            on_click=lambda: session.update_settings(
                selection_seed=(settings.selection_seed or 0) + 1
            ),
        )

    api_ready = bool(get_api_key())
    if not api_ready:
        st.warning(
            "OPENAI_API_KEY belum diatur. Tambahkan ke `.env` atau Streamlit secrets, "
            "lalu restart aplikasi. Kamar dan roster tetap bisa dijelajahi."
        )

    run_disabled = agenda is None or not api_ready
    if st.button(
        "Panggil Sidang",
        type="primary",
        icon=":material/play_arrow:",
        width="stretch",
        disabled=run_disabled,
    ):
        if agenda is not None:
            session.set_pending_agenda(agenda)
            session.set_run_started(False)
            session.clear_draft_session()
            session.set_running(True)
            st.rerun()


def _render_chamber_block(
    roster,
    factions,
    active: CouncilSession | None,
    *,
    key: str,
    speaking_id: int | None = None,
) -> None:
    active_ids = (
        {participant.member_id for participant in active.committee.participants}
        if active
        else set()
    )
    selected_id = session.get_focus_member_id()
    clicked = render_chamber(
        roster,
        factions,
        active_ids=active_ids,
        speaking_id=speaking_id,
        selected_id=selected_id,
        key=key,
    )
    if clicked is not None and clicked != selected_id:
        session.set_focus_member_id(clicked)
        session.set_selected_member_id(clicked)
        st.rerun()


def _render_fallback_select(roster, active: CouncilSession | None) -> None:
    labels = {
        member.id: f"{member.name} · {member.faction} · {member.commission}"
        for member in roster
    }
    with st.expander("Cari anggota (580)", icon=":material/search:"):
        member_id = st.selectbox(
            "Pilih anggota",
            options=[member.id for member in roster],
            format_func=lambda value: labels[value],
            key="chamber_member_select",
        )
        if st.button("Lihat profil", icon=":material/person:", key="chamber_profile"):
            session.set_focus_member_id(member_id)
            session.set_selected_member_id(member_id)
            st.rerun()


def _render_header(active: CouncilSession | None) -> None:
    with st.container(horizontal=True):
        if active is None:
            st.badge("Siaga", icon=":material/meeting_room:", color="blue")
        elif active.status == "complete":
            st.badge("Selesai", icon=":material/check_circle:", color="green")
        elif active.status == "error":
            st.badge("Gagal", icon=":material/error:", color="red")
        else:
            st.badge("Bersidang", icon=":material/graphic_eq:", color="orange")
        st.badge("580 kursi", icon=":material/event_seat:", color="gray")
        st.badge(
            f"{len(active.committee.participants)} aktif" if active else "Belum ada sidang",
            icon=":material/groups:",
            color="violet" if active else "gray",
        )


def _render_active_summary(active: CouncilSession) -> None:
    st.markdown(f"#### {active.agenda.title}")
    with st.container(horizontal=True):
        st.badge(active.agenda.category, color="blue")
        st.badge(active.agenda.province, color="gray")
        if active.decision:
            ui.consensus_badge(active.decision.consensus)
    st.caption(
        f"{len(active.committee.participants)} peserta · "
        f"{active.metrics.total_calls} panggilan · "
        f"{format_duration(active.metrics.duration_ms)} · "
        f"{active.metrics.total_tokens:,} token"
    )
    if active.error:
        st.error(active.error)
    if st.button("Sidang baru", icon=":material/add:", width="stretch"):
        session.clear_active_session()
        st.rerun()
    st.download_button(
        "Unduh dossier",
        data=render_dossier(active),
        file_name=dossier_filename(active),
        mime="text/markdown",
        icon=":material/download:",
        width="stretch",
        key=f"download_{active.id}",
    )
    try:
        st.page_link(
            "app_pages/archive.py",
            label="Buka arsip",
            icon=":material/history:",
        )
    except Exception:  # noqa: BLE001 - page links need navigation context
        st.caption("Arsip tersedia di navigasi atas.")


def _render_transcript(council_session: CouncilSession, *, live: bool) -> None:
    absent = [
        member
        for member in council_session.members
        if any(
            absorption.member_id == member.id and absorption.error
            for absorption in council_session.absorptions
        )
    ]
    if absent:
        st.warning("Tidak hadir: " + ", ".join(member.name for member in absent))

    if council_session.chair_opening:
        with st.container(border=True):
            st.caption("Pembukaan Ketua Komisi")
            st.write(council_session.chair_opening.remarks)

    rounds = sorted({statement.round for statement in council_session.statements})
    for round_no in rounds:
        title = "Pandangan awal" if round_no == 1 else "Debat"
        st.markdown(f"##### Putaran {round_no} · {title}")
        statements = [
            statement
            for statement in council_session.statements
            if statement.round == round_no
        ]
        for index, statement in enumerate(statements):
            member = next(
                (
                    candidate
                    for candidate in council_session.members
                    if candidate.id == statement.member_id
                ),
                None,
            )
            if member is None:
                continue
            target = (
                next(
                    (
                        item
                        for item in council_session.members
                        if item.id == statement.responds_to
                    ),
                    None,
                )
                if statement.responds_to
                else None
            )
            ui.render_statement(
                statement,
                member,
                key_prefix=f"{council_session.id}_{round_no}_{index}",
                on_profile=None if live else _set_profile,
                on_focus=None if live else _set_focus,
                responds_to_name=target.name if target else None,
            )

    if council_session.chair_closing:
        with st.container(border=True):
            st.caption("Penutupan Ketua Komisi")
            st.write(council_session.chair_closing.summary)
            st.caption(
                " | ".join(council_session.chair_closing.points_of_disagreement)
                or "Tidak ada perbedaan yang dicatat."
            )


def _render_transparency(active: CouncilSession) -> None:
    ui.render_metrics(active)
    st.markdown("**Komposisi dan alasan pemilihan**")
    st.write(active.committee.rationale)
    rows = []
    for participant in active.committee.participants:
        member = next(
            (item for item in active.members if item.id == participant.member_id),
            None,
        )
        if member is None:
            continue
        rows.append(
            {
                "Nama": member.name,
                "Fraksi": member.faction,
                "Koalisi": member.coalition,
                "Komisi": member.commission,
                "Dapil": member.dapil,
                "Alasan": participant.selection_reason,
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")

    absences = [
        (member, absorption)
        for member in active.members
        for absorption in active.absorptions
        if absorption.member_id == member.id and absorption.error
    ]
    if absences:
        st.markdown("**Absensi**")
        for member, absorption in absences:
            st.markdown(f"- {member.name}: {absorption.error}")

    st.markdown("**Baseline manusia (ilustratif)**")
    settings = session.get_settings()
    st.session_state.setdefault("baseline_hours", settings.human_hearing_hours)
    st.session_state.setdefault("baseline_staff", settings.human_staff)
    st.session_state.setdefault("baseline_days", settings.human_days)
    columns = st.columns(3)
    with columns[0]:
        hearing_hours = st.number_input(
            "Durasi rapat (jam)", min_value=0.0, step=0.5, key="baseline_hours"
        )
    with columns[1]:
        staff = st.number_input(
            "Staf persiapan", min_value=0, step=1, key="baseline_staff"
        )
    with columns[2]:
        days = st.number_input(
            "Hari persiapan", min_value=0, step=1, key="baseline_days"
        )
    baseline = human_baseline_summary(
        active.metrics.duration_ms,
        float(hearing_hours),
        int(staff),
        int(days),
    )
    metrics = st.columns(2)
    metrics[0].metric("Waktu AI", f"{baseline['ai_minutes']} menit")
    metrics[1].metric(
        "Baseline manusia",
        f"{baseline['human_total_hours']} jam",
        help="Rapat + persiapan staf. Ilustratif, bukan angka resmi.",
    )
    st.caption(
        "Baseline manusia bersifat ilustratif dan dapat diubah. Angka resmi "
        "memerlukan sumber."
    )


def _render_results(active: CouncilSession) -> None:
    tabs = st.tabs(
        ["Risalah", "Keputusan", "Tindak Lanjut", "Verifikasi", "Transparansi"]
    )
    with tabs[0]:
        _render_transcript(active, live=False)
    with tabs[1]:
        if active.decision:
            ui.render_decision(active.decision)
        else:
            st.info("Rumusan komisi belum tersedia.")
        st.markdown("**Sebaran sikap anggota**")
        st.bar_chart(ui.stance_counts(active.absorptions))
    with tabs[2]:
        if active.follow_up:
            ui.render_followup(active.follow_up)
        else:
            st.info("Rencana tindak lanjut belum tersedia.")
    with tabs[3]:
        if active.verification:
            ui.render_verification(active.verification)
        else:
            st.warning(
                "Verifikasi tidak tersedia. Sesi tetap disimpan; periksa transkrip "
                "dan catatan tahap di bawah."
            )
            for stage in active.metrics.stages:
                if stage.stage == "verify":
                    for error in stage.errors:
                        st.caption(error)
    with tabs[4]:
        _render_transparency(active)
    st.download_button(
        "Unduh dossier lengkap",
        data=render_dossier(active),
        file_name=dossier_filename(active),
        mime="text/markdown",
        icon=":material/download:",
        key=f"download_results_{active.id}",
    )


def _render_empty_state() -> None:
    st.markdown("#### Cara kerja sidang")
    st.markdown(
        "Aplikasi ini mensimulasikan tiga fungsi DPR: **menyerap**, **menghimpun**, "
        "dan **menindaklanjuti** aspirasi rakyat.\n\n"
        "1. **BAM** memetakan aspirasi ke komisi yang relevan.\n"
        "2. **N-1 anggota + satu ketua** dipilih dari 580 persona fiktif "
        "(default 8 + 1).\n"
        "3. **Menyerap** berjalan paralel, lalu **debat putaran kedua** berjalan "
        "berurutan agar setiap pembicara menanggapi pembicara sebelumnya.\n"
        "4. Hasilnya: risalah, keputusan, tindak lanjut, audit, dan dossier."
    )
    st.caption(
        "Klik kursi mana pun untuk melihat profil anggota. Warna kursi mengikuti fraksi."
    )


def _draw_live_chamber(
    slot,
    roster,
    factions,
    council_session: CouncilSession,
    speaking_id: int | None,
) -> None:
    active_ids = {
        participant.member_id
        for participant in council_session.committee.participants
    }
    with slot.container():
        render_chamber(
            roster,
            factions,
            active_ids=active_ids,
            speaking_id=speaking_id,
            selected_id=session.get_focus_member_id(),
            key=f"chamber_live_{len(council_session.statements)}",
            interactive=False,
        )


def _render_interrupted_run() -> None:
    draft = session.get_draft_session()
    st.warning(
        "Sidang sebelumnya terputus sebelum selesai. Tidak ada panggilan model baru "
        "yang dijalankan sampai Anda memilih tindakan."
    )
    if draft is not None:
        with st.container(border=True):
            st.markdown(f"**{draft.agenda.title}**")
            st.caption(
                f"{len(draft.absorptions)} tanggapan · "
                f"{len(draft.statements)} pernyataan · "
                f"{draft.metrics.total_calls} panggilan tersimpan"
            )
        columns = st.columns(2)
        if columns[0].button(
            "Lanjutkan dari awal",
            type="primary",
            icon=":material/restart_alt:",
            width="stretch",
        ):
            session.set_run_started(False)
            session.clear_draft_session()
            st.rerun()
        if columns[1].button(
            "Batalkan & simpan",
            icon=":material/save:",
            width="stretch",
        ):
            draft.status = "error"
            draft.error = "Sidang dihentikan sebelum selesai."
            session.add_session(draft)
            session.set_running(False)
            session.set_run_started(False)
            session.clear_draft_session()
            session.clear_pending_agenda()
            st.rerun()
        st.caption(
            "Lanjutkan dari awal memulai ulang panggilan model dan biaya baru. "
            "Batalkan & simpan menyimpan transkrip parsial sebagai sesi gagal."
        )
        return

    columns = st.columns(2)
    if columns[0].button("Mulai ulang", type="primary", width="stretch"):
        session.set_run_started(False)
        st.rerun()
    if columns[1].button("Batalkan", width="stretch"):
        session.set_running(False)
        session.set_run_started(False)
        session.clear_pending_agenda()
        st.rerun()


def _render_run_mode(roster, factions) -> None:
    agenda = session.get_pending_agenda()
    if agenda is None:
        session.set_running(False)
        session.set_run_started(False)
        st.rerun()
        return

    if session.is_run_started():
        _render_interrupted_run()
        return
    session.set_run_started(True)

    settings = session.get_settings()
    config = PipelineConfig(
        participants=settings.participants,
        rounds=settings.rounds,
        effort=settings.effort,
        selection_seed=settings.selection_seed,
    )
    st.markdown("#### Sidang berlangsung")
    st.caption(f"Agenda: {agenda.title}")
    columns = st.columns([2, 1])
    with columns[0]:
        chamber_slot = st.empty()
    with columns[1]:
        status = st.status("Menyiapkan sidang...", expanded=True)
        progress = st.progress(0.0)
        latest = st.empty()
    transcript_slot = st.empty()
    draft: CouncilSession | None = None
    speaking_id: int | None = None

    try:
        for event in run_session(
            agenda,
            config,
            roster=roster,
            llm_factory=session_model,
        ):
            if event.type == "session_started":
                draft = event.data["session"]
                session.set_draft_session(draft)
                _draw_live_chamber(chamber_slot, roster, factions, draft, None)
                status.update(label="Sidang dibuka. Menyerap aspirasi...")
            elif event.type == "stage_started":
                status.update(label=event.message or "Bekerja...")
                progress.progress(_STAGE_PROGRESS.get(event.stage, 0.1))
            elif event.type == "member_absorbed" and draft is not None:
                absorption = event.data["absorption"]
                member = next(
                    (item for item in draft.members if item.id == absorption.member_id),
                    None,
                )
                latest.caption(
                    f"{member.name if member else 'Anggota'} selesai menyerap aspirasi."
                )
            elif event.type == "statement" and draft is not None:
                statement = event.data["statement"]
                speaking_id = statement.member_id
                _draw_live_chamber(
                    chamber_slot, roster, factions, draft, speaking_id
                )
                with transcript_slot.container():
                    _render_transcript(draft, live=True)
                member = next(
                    (item for item in draft.members if item.id == speaking_id),
                    None,
                )
                latest.caption(
                    f"Pernyataan terbaru: {member.name if member else speaking_id}"
                )
            elif event.type == "error":
                st.error(event.message)
            elif event.type == "session_completed":
                final = event.data["session"]
                session.add_session(final)
                session.set_running(False)
                session.set_run_started(False)
                session.clear_draft_session()
                session.clear_pending_agenda()
                if final.status == "error":
                    status.update(label="Sidang gagal", state="error")
                else:
                    status.update(label="Sidang selesai", state="complete")
                st.rerun()
    except Exception as exc:  # noqa: BLE001 - show setup/runtime errors
        if draft is not None:
            draft.status = "error"
            draft.error = f"Sidang gagal: {exc}"
            session.add_session(draft)
        session.set_running(False)
        session.set_run_started(False)
        session.clear_draft_session()
        session.clear_pending_agenda()
        status.update(label="Sidang gagal", state="error")
        st.error(f"Tidak dapat menyelesaikan sidang: {exc}")
        st.rerun()


def session_model(effort: str):
    """Late import keeps Streamlit caching out of the pipeline module."""
    from ..runtime import get_llm

    return get_llm(effort)


def render() -> None:
    session.init_session_state()
    roster = get_roster()
    factions = get_factions()

    if session.is_running():
        _render_run_mode(roster, factions)
        return

    active = session.get_active_session()
    _render_header(active)
    _open_selected_member()

    columns = st.columns([2, 1])
    with columns[0]:
        _render_chamber_block(
            roster,
            factions,
            active,
            key="chamber_idle",
        )
        ui.render_faction_legend(factions)
        _render_fallback_select(roster, active)
    with columns[1]:
        if active is not None:
            _render_active_summary(active)
        else:
            _render_agenda_card(roster)

    if active is not None:
        _render_results(active)
    else:
        _render_empty_state()
