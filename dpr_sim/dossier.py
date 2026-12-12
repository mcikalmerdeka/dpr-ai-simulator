"""Markdown dossier generation for a completed session."""

from __future__ import annotations

import re

from .config import (
    DEFAULT_HUMAN_DAYS,
    DEFAULT_HUMAN_HEARING_HOURS,
    DEFAULT_HUMAN_STAFF,
    SYNTHETIC_DISCLAIMER,
)
from .domain import CouncilSession, Member
from .metrics import format_duration, human_baseline_summary
from .models import MODEL_LABEL


def _member(session: CouncilSession, member_id: int) -> Member | None:
    return next((member for member in session.members if member.id == member_id), None)


def _participants_table(session: CouncilSession) -> list[str]:
    lines = [
        "| Nama | Fraksi | Koalisi | Komisi | Dapil | Peran | Alasan terpilih |",
        "|---|---|---|---|---|---|---|",
    ]
    for participant in session.committee.participants:
        member = _member(session, participant.member_id)
        if member is None:
            continue
        role = "Ketua" if participant.is_chair else "Anggota"
        lines.append(
            f"| {member.name} | {member.faction} | {member.coalition} | "
            f"{member.commission} | {member.dapil}, {member.province} | {role} | "
            f"{participant.selection_reason} |"
        )
    return lines


def _transcript(session: CouncilSession) -> list[str]:
    lines: list[str] = []
    rounds = sorted({statement.round for statement in session.statements})
    for round_no in rounds:
        lines.append(f"### Putaran {round_no}")
        lines.append("")
        for statement in (s for s in session.statements if s.round == round_no):
            member = _member(session, statement.member_id)
            name = member.name if member else f"Anggota {statement.member_id}"
            faction = member.faction if member else "?"
            commission = member.commission if member else "?"
            lines.append(f"**{name}** ({faction}, {commission}) — {statement.kind}")
            if statement.responds_to:
                target = _member(session, statement.responds_to)
                if target:
                    lines.append(f"*Menanggapi {target.name}*")
            lines.append(f"> {statement.text}")
            lines.append("")
    if not lines:
        lines.append("_Tidak ada pernyataan._")
    return lines


def render_dossier(session: CouncilSession) -> str:
    """Render a self-contained Markdown record of one session."""
    lines = [
        f"# Risalah Sidang — {session.agenda.title}",
        "",
        f"**Tanggal:** {session.created_at.strftime('%d %B %Y, %H:%M')}",
        f"**Status:** {session.status}",
        f"**Model:** {MODEL_LABEL}",
        "",
        f"> {SYNTHETIC_DISCLAIMER}",
        "",
        "## Agenda",
        "",
        session.agenda.content,
        "",
        f"- Kategori: {session.agenda.category}",
        f"- Sumber: {session.agenda.province}",
        f"- Prioritas: {session.agenda.priority}",
        "",
        "## Routing BAM",
        "",
        f"- Komisi utama: {session.routing.primary_commission}",
    ]
    if session.routing.secondary_commission:
        lines.append(f"- Komisi lintas bidang: {session.routing.secondary_commission}")
    lines.extend([f"- Alasan: {session.routing.rationale}", "", "## Peserta", ""])
    lines.extend(_participants_table(session))
    lines.append("")

    absences = [
        (member, absorption)
        for member in session.members
        for absorption in session.absorptions
        if absorption.member_id == member.id and absorption.error
    ]
    if absences:
        lines.extend(["## Absensi", ""])
        for member, absorption in absences:
            lines.append(f"- **{member.name}**: {absorption.error}")
        lines.append("")

    if session.briefing:
        lines.extend(
            [
                "## Briefing Sekretariat",
                "",
                f"- Tema: {', '.join(session.briefing.themes)}",
                f"- Ketegangan: {', '.join(session.briefing.tensions)}",
                f"- Pertanyaan terbuka: {', '.join(session.briefing.unanswered_questions)}",
                f"- Fokus: {session.briefing.suggested_focus}",
                "",
            ]
        )

    if session.chair_opening:
        lines.extend(
            [
                "## Pembukaan Ketua",
                "",
                session.chair_opening.remarks,
                "",
            ]
        )

    lines.extend(["## Transkrip", ""])
    lines.extend(_transcript(session))

    if session.chair_closing:
        lines.extend(
            [
                "## Penutupan Ketua",
                "",
                session.chair_closing.summary,
                "",
                "**Titik kesepakatan:**",
                *[f"- {item}" for item in session.chair_closing.points_of_agreement],
                "",
                "**Titik perbedaan:**",
                *[f"- {item}" for item in session.chair_closing.points_of_disagreement],
                "",
                f"**Instruksi drafting:** {session.chair_closing.instructions}",
                "",
            ]
        )

    if session.decision:
        decision = session.decision
        lines.extend(
            [
                "## Keputusan",
                "",
                f"**Konsensus:** {decision.consensus}",
                f"**Dasar konsensus:** {decision.consensus_basis}",
                "",
                decision.summary,
                "",
                "**Poin disepakati:**",
                *[f"- {item}" for item in decision.agreed_points],
                "",
                "**Isu belum selesai:**",
                *([f"- {item}" for item in decision.unresolved_issues] or ["- Tidak ada"]),
                "",
                f"**Catatan minoritas:** {decision.minority_notes or 'Tidak ada'}",
                "",
                "**Posisi fraksi:**",
                *[f"- {faction}: {position}" for faction, position in decision.faction_positions.items()],
                "",
            ]
        )

    if session.follow_up:
        follow_up = session.follow_up
        lines.extend(
            [
                "## Tindak Lanjut",
                "",
                f"**Mekanisme:** {follow_up.mechanism}",
                f"**Timeline:** {follow_up.timeline}",
                "",
                "**Langkah:**",
                *[f"- {item}" for item in follow_up.steps],
                "",
                "**Indikator keberhasilan:**",
                *[f"- {item}" for item in follow_up.success_indicators],
                "",
                f"**Rentang anggaran:** {follow_up.budget_range}",
                "**Asumsi anggaran:**",
                *[f"- {item}" for item in follow_up.budget_assumptions],
                "",
                "**Sumber dana:**",
                *[f"- {item}" for item in follow_up.funding_sources],
                "",
                "**Pihak terlibat:**",
                *[f"- {item}" for item in follow_up.stakeholders],
                "",
                "**Risiko:**",
                *[f"- {item}" for item in follow_up.risks],
                "",
                f"> {follow_up.disclaimer}",
                "",
            ]
        )

    if session.verification:
        verification = session.verification
        lines.extend(
            [
                "## Verifikasi",
                "",
                f"**Keputusan grounded:** "
                f"{'Ya' if verification.decision_grounded else 'Tidak'}",
                f"**Tindak lanjut wajar:** "
                f"{'Ya' if verification.follow_up_appropriate else 'Tidak'}",
                f"**Keyakinan:** {verification.confidence:.0%}",
                "",
                "**Klaim tidak didukung:**",
                *([f"- {item}" for item in verification.unsupported_claims] or ["- Tidak ada"]),
                "",
                "**Masalah:**",
                *([f"- {item}" for item in verification.issues] or ["- Tidak ada"]),
                "",
                f"**Catatan:** {verification.notes or 'Tidak ada'}",
                "",
            ]
        )

    metrics = session.metrics
    lines.extend(
        [
            "## Metrik",
            "",
            "| Tahap | Panggilan | Prompt | Completion | Total token | Durasi |",
            "|---|---|---|---|---|---|",
            *[
                f"| {stage.stage} | {stage.calls} | {stage.prompt_tokens} | "
                f"{stage.completion_tokens} | {stage.total_tokens} | "
                f"{format_duration(stage.duration_ms)} |"
                for stage in metrics.stages
            ],
            "",
            f"**Total panggilan:** {metrics.total_calls} · "
            f"**Total token:** {metrics.total_tokens:,} · "
            f"**Durasi:** {format_duration(metrics.duration_ms)}",
        ]
    )
    if metrics.estimated_cost_usd is not None:
        lines.append(f"**Estimasi biaya:** ${metrics.estimated_cost_usd:.6f}")
    else:
        lines.append("**Estimasi biaya:** tarif USD belum dikonfigurasi")
    baseline = human_baseline_summary(
        metrics.duration_ms,
        DEFAULT_HUMAN_HEARING_HOURS,
        DEFAULT_HUMAN_STAFF,
        DEFAULT_HUMAN_DAYS,
    )
    lines.append(
        f"**Baseline manusia ilustratif:** {baseline['human_total_hours']} jam "
        f"(rapat {baseline['human_hearing_hours']} jam + persiapan "
        f"{baseline['human_staff']:.0f} staf × {baseline['human_days']:.0f} hari)."
    )

    stage_errors = [
        (stage.stage, error)
        for stage in metrics.stages
        for error in stage.errors
    ]
    if session.error or stage_errors:
        lines.extend(["", "## Catatan & error", ""])
        if session.error:
            lines.append(f"- **Error sesi:** {session.error}")
        for stage_name, error in stage_errors:
            lines.append(f"- **{stage_name}:** {error}")
    lines.extend(
        [
            "",
            "---",
            "",
            f"> {SYNTHETIC_DISCLAIMER}",
            "",
        ]
    )
    return "\n".join(lines)


def dossier_filename(session: CouncilSession) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", session.agenda.title.casefold()).strip("-")[:50]
    date = session.created_at.strftime("%Y-%m-%d")
    return f"risalah-{date}-{slug or 'aspirasi'}.md"
