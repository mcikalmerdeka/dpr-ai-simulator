"""The simulation pipeline: roster selection, agent calls, and streamed events."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

from .agents import (
    StageResult,
    absorb_member,
    chair_close,
    chair_open,
    compile_briefing,
    debate_turn,
    decide,
    follow_up,
    verify,
)
from .commissions import commission_by_id
from .config import (
    DEFAULT_PARTICIPANTS,
    DEFAULT_ROUNDS,
    MAX_DEBATERS,
    MAX_PARTICIPANTS,
    MIN_PARTICIPANTS,
    get_cost_rates,
)
from .domain import (
    Absorption,
    Agenda,
    CallUsage,
    ChairOpening,
    CouncilSession,
    Member,
    PipelineEvent,
    StageMetrics,
    Statement,
)
from .metrics import estimate_cost
from .models import (
    DEFAULT_EFFORT,
    EFFORT_LEVELS,
    build_language_model,
    effort_for_stage,
)
from .roster import build_roster
from .selection import (
    build_routing,
    select_committee,
    select_debate_speakers,
)


class PipelineConfig(BaseModel):
    """User-controlled settings for one session."""

    participants: int = Field(default=DEFAULT_PARTICIPANTS, ge=MIN_PARTICIPANTS, le=MAX_PARTICIPANTS)
    rounds: int = Field(default=DEFAULT_ROUNDS, ge=1, le=2)
    effort: str = DEFAULT_EFFORT
    selection_seed: int | None = None
    max_debaters: int = Field(default=MAX_DEBATERS, ge=2, le=MAX_DEBATERS)

    @field_validator("effort")
    @classmethod
    def _known_effort(cls, value: str) -> str:
        if value not in EFFORT_LEVELS:
            raise ValueError(f"Effort must be one of: {', '.join(EFFORT_LEVELS)}")
        return value


@dataclass
class StageOutcome:
    ok: bool
    error: str | None = None


def _event(event_type: str, stage: str, message: str = "", data: dict | None = None) -> PipelineEvent:
    return PipelineEvent(
        type=event_type,
        stage=stage,
        message=message,
        data=data or {},
    )


def _add_usage(stage: StageMetrics, usage: CallUsage) -> None:
    stage.calls += usage.calls
    stage.prompt_tokens += usage.prompt_tokens
    stage.completion_tokens += usage.completion_tokens
    stage.total_tokens += usage.total_tokens


def _finish_stage(session: CouncilSession, stage: StageMetrics, started: float) -> None:
    stage.duration_ms = int((time.perf_counter() - started) * 1000)
    session.metrics.add_stage(stage)


def _error_absorption(member: Member, result) -> Absorption:
    return Absorption(
        member_id=member.id,
        relevance="Rendah",
        stance="Netral",
        constituency_impact="Data tidak tersedia.",
        key_points=["Data tidak tersedia.", "Perlu klarifikasi."],
        critical_question="",
        internal_notes="",
        opening_statement="",
        error=result.error or "Tidak ada respons",
        usage=result.usage,
    )


def _absorb_stage(
    runner,
    model,
    agenda: Agenda,
    routing,
    commission,
    session: CouncilSession,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    stage = StageMetrics(stage="absorb")
    started = time.perf_counter()
    yield _event("stage_started", "absorb", "Menyerap aspirasi...")

    for batch_start in range(0, len(members), 4):
        batch = members[batch_start : batch_start + 4]
        results = runner.run(
            asyncio.gather(
                *(
                    absorb_member(model, member, agenda, routing, commission)
                    for member in batch
                ),
                return_exceptions=True,
            )
        )
        for member, result in zip(batch, results, strict=True):
            if isinstance(result, Exception):
                result = StageResult(
                    value=None,
                    usage=CallUsage(),
                    error=f"{type(result).__name__}: {result}",
                )
            _add_usage(stage, result.usage)
            absorption = result.value or _error_absorption(member, result)
            session.absorptions.append(absorption)
            if absorption.error:
                stage.errors.append(f"{member.name}: {absorption.error}")
            yield _event(
                "member_absorbed",
                "absorb",
                member.name,
                {"absorption": absorption},
            )

    _finish_stage(session, stage, started)
    yield _event(
        "stage_completed",
        "absorb",
        f"{len(session.absorptions)} tanggapan dikumpulkan",
    )
    if not any(absorption.error is None for absorption in session.absorptions):
        return StageOutcome(False, "Tidak ada anggota yang berhasil menyerap aspirasi.")
    return StageOutcome(True)


def _compile_stage(
    runner,
    model,
    agenda: Agenda,
    routing,
    session: CouncilSession,
    committee,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    stage = StageMetrics(stage="compile")
    started = time.perf_counter()
    yield _event("stage_started", "compile", "Menghimpun tanggapan...")
    result = runner.run(
        compile_briefing(
            model,
            agenda,
            routing,
            session.absorptions,
            committee,
            members,
        )
    )
    _add_usage(stage, result.usage)
    if result.value is None:
        stage.errors.append(result.error or "Gagal menghimpun tanggapan.")
        _finish_stage(session, stage, started)
        return StageOutcome(False, result.error or "Gagal menghimpun tanggapan.")
    session.briefing = result.value
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "compile", "Briefing komisi siap")
    return StageOutcome(True)


def _chair_open_stage(
    runner,
    model,
    chair: Member,
    agenda: Agenda,
    routing,
    session: CouncilSession,
    committee,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    if session.briefing is None:
        return StageOutcome(False, "Briefing tidak tersedia.")
    stage = StageMetrics(stage="chair_open")
    started = time.perf_counter()
    yield _event("stage_started", "chair_open", "Ketua membuka sidang...")
    result = runner.run(
        chair_open(
            model,
            chair,
            agenda,
            routing,
            session.briefing,
            committee,
            members,
        )
    )
    _add_usage(stage, result.usage)
    if result.value is None:
        stage.errors.append(result.error or "Pembukaan ketua gagal.")
        session.chair_opening = ChairOpening(
            remarks="Sidang dibuka. Kita akan mendengar pandangan setiap anggota."
        )
    else:
        session.chair_opening = result.value
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "chair_open", "Sidang dibuka")
    return StageOutcome(True)


def _round_one_stage(session: CouncilSession) -> Iterator[PipelineEvent]:
    stage = StageMetrics(stage="round_1")
    started = time.perf_counter()
    yield _event("stage_started", "round_1", "Pandangan awal anggota...")
    for absorption in session.absorptions:
        if absorption.error:
            continue
        statement = Statement(
            member_id=absorption.member_id,
            round=1,
            kind="Pernyataan",
            text=absorption.opening_statement,
        )
        session.statements.append(statement)
        yield _event("statement", "round_1", "", {"statement": statement})
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "round_1", "Pandangan awal selesai")
    return StageOutcome(True)


def _debate_stage(
    runner,
    model,
    agenda: Agenda,
    config: PipelineConfig,
    session: CouncilSession,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    if config.rounds < 2:
        return StageOutcome(True)
    if session.briefing is None:
        return StageOutcome(False, "Briefing tidak tersedia.")
    stage = StageMetrics(stage="debate")
    started = time.perf_counter()
    yield _event("stage_started", "debate", "Debat antar anggota...")
    by_id = {member.id: member for member in members}
    speakers = select_debate_speakers(
        session.committee,
        session.absorptions,
        agenda,
        members,
        config.max_debaters,
    )
    for member_id in speakers:
        speaker = by_id[member_id]
        result = runner.run(
            debate_turn(
                model,
                speaker,
                agenda,
                session.briefing,
                session.statements,
                2,
                members,
            )
        )
        _add_usage(stage, result.usage)
        if result.value is None:
            stage.errors.append(f"{speaker.name}: {result.error}")
            continue
        session.statements.append(result.value)
        yield _event("statement", "debate", "", {"statement": result.value})
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "debate", f"{len(speakers)} anggota berdebat")
    return StageOutcome(True)


def _chair_close_stage(
    runner,
    model,
    chair: Member,
    agenda: Agenda,
    session: CouncilSession,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    stage = StageMetrics(stage="chair_close")
    started = time.perf_counter()
    yield _event("stage_started", "chair_close", "Ketua menutup sidang...")
    absent_names = [
        member.name
        for member in members
        if any(
            absorption.member_id == member.id and absorption.error
            for absorption in session.absorptions
        )
    ]
    result = runner.run(
        chair_close(
            model,
            chair,
            agenda,
            session.statements,
            members,
            absent_names=absent_names,
        )
    )
    _add_usage(stage, result.usage)
    if result.value is None:
        stage.errors.append(result.error or "Penutupan ketua gagal.")
    else:
        session.chair_closing = result.value
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "chair_close", "Sidang ditutup")
    return StageOutcome(True)


def _decision_stage(
    runner,
    model,
    chair: Member,
    agenda: Agenda,
    session: CouncilSession,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    if session.briefing is None:
        return StageOutcome(False, "Briefing tidak tersedia.")
    stage = StageMetrics(stage="decision")
    started = time.perf_counter()
    yield _event("stage_started", "decision", "Merumuskan keputusan...")
    result = runner.run(
        decide(
            model,
            chair,
            agenda,
            session.briefing,
            session.statements,
            members,
        )
    )
    _add_usage(stage, result.usage)
    if result.value is None:
        stage.errors.append(result.error or "Rumusan komisi gagal.")
        _finish_stage(session, stage, started)
        return StageOutcome(False, result.error or "Rumusan komisi gagal.")
    session.decision = result.value
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "decision", "Keputusan komisi siap")
    return StageOutcome(True)


def _followup_stage(
    runner,
    model,
    chair: Member,
    agenda: Agenda,
    session: CouncilSession,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    if session.decision is None:
        return StageOutcome(False, "Keputusan belum tersedia.")
    stage = StageMetrics(stage="follow_up")
    started = time.perf_counter()
    yield _event("stage_started", "follow_up", "Menyusun tindak lanjut...")
    result = runner.run(
        follow_up(
            model,
            chair,
            agenda,
            session.decision,
            session.statements,
            members,
        )
    )
    _add_usage(stage, result.usage)
    if result.value is None:
        stage.errors.append(result.error or "Rencana tindak lanjut gagal.")
        _finish_stage(session, stage, started)
        return StageOutcome(False, result.error or "Rencana tindak lanjut gagal.")
    session.follow_up = result.value
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "follow_up", "Rencana tindak lanjut siap")
    return StageOutcome(True)


def _verify_stage(
    runner,
    model,
    agenda: Agenda,
    session: CouncilSession,
    members: list[Member],
) -> Iterator[PipelineEvent]:
    stage = StageMetrics(stage="verify")
    started = time.perf_counter()
    yield _event("stage_started", "verify", "Mengaudit hasil sidang...")
    result = runner.run(
        verify(
            model,
            agenda,
            session.decision,
            session.follow_up,
            session.statements,
            members,
        )
    )
    _add_usage(stage, result.usage)
    if result.value is None:
        stage.errors.append(result.error or "Verifikasi gagal.")
    else:
        session.verification = result.value
    _finish_stage(session, stage, started)
    yield _event("stage_completed", "verify", "Audit selesai")
    return StageOutcome(True)


def _fail(session: CouncilSession, message: str) -> Iterator[PipelineEvent]:
    session.status = "error"
    session.error = message
    yield _event("error", "", message)
    yield _event(
        "session_completed",
        "done",
        "Sidang gagal",
        {"session": session},
    )


def _run_session_impl(
    agenda: Agenda,
    config: PipelineConfig | None = None,
    *,
    roster: list[Member] | None = None,
    llm_factory=None,
    session_holder: dict | None = None,
) -> Iterator[PipelineEvent]:
    config = config or PipelineConfig()
    roster = roster or build_roster()
    llm_factory = llm_factory or build_language_model

    user_effort = config.effort
    compile_effort = effort_for_stage("compile", user_effort)
    verify_effort = effort_for_stage("verify", user_effort)
    models = {
        effort: llm_factory(effort)
        for effort in {user_effort, compile_effort, verify_effort}
    }

    routing = build_routing(agenda)
    committee = select_committee(
        roster,
        agenda,
        config.participants,
        config.selection_seed,
    )
    by_id = {member.id: member for member in roster}
    active_members = [by_id[participant.member_id] for participant in committee.participants]
    chair = by_id[committee.chair_id]
    commission = commission_by_id(routing.primary_commission)
    members_to_absorb = [
        by_id[participant.member_id]
        for participant in committee.participants
        if not participant.is_chair
    ]

    session = CouncilSession(
        id=uuid4().hex,
        agenda=agenda,
        routing=routing,
        committee=committee,
        members=active_members,
        status="running",
    )
    if session_holder is not None:
        session_holder["session"] = session
    yield _event(
        "session_started",
        "bam",
        "Sidang disiapkan",
        {"session": session},
    )

    with asyncio.Runner() as runner:
        outcome = yield from _absorb_stage(
            runner,
            models[user_effort],
            agenda,
            routing,
            commission,
            session,
            members_to_absorb,
        )
        if not outcome.ok:
            yield from _fail(session, outcome.error or "Menyerap gagal.")
            return

        outcome = yield from _compile_stage(
            runner,
            models[compile_effort],
            agenda,
            routing,
            session,
            committee,
            active_members,
        )
        if not outcome.ok:
            yield from _fail(session, outcome.error or "Menghimpun gagal.")
            return

        outcome = yield from _chair_open_stage(
            runner,
            models[user_effort],
            chair,
            agenda,
            routing,
            session,
            committee,
            active_members,
        )
        if not outcome.ok:
            yield from _fail(session, outcome.error or "Pembukaan gagal.")
            return

        yield from _round_one_stage(session)

        outcome = yield from _debate_stage(
            runner,
            models[user_effort],
            agenda,
            config,
            session,
            active_members,
        )
        if not outcome.ok:
            yield from _fail(session, outcome.error or "Debat gagal.")
            return

        yield from _chair_close_stage(
            runner,
            models[user_effort],
            chair,
            agenda,
            session,
            active_members,
        )

        outcome = yield from _decision_stage(
            runner,
            models[user_effort],
            chair,
            agenda,
            session,
            active_members,
        )
        if not outcome.ok:
            yield from _fail(session, outcome.error or "Rumusan gagal.")
            return

        outcome = yield from _followup_stage(
            runner,
            models[user_effort],
            chair,
            agenda,
            session,
            active_members,
        )
        if not outcome.ok:
            yield from _fail(session, outcome.error or "Tindak lanjut gagal.")
            return

        yield from _verify_stage(
            runner,
            models[verify_effort],
            agenda,
            session,
            active_members,
        )

    session.status = "complete"
    input_rate, output_rate = get_cost_rates()
    session.metrics.estimated_cost_usd = estimate_cost(
        CallUsage(
            prompt_tokens=session.metrics.prompt_tokens,
            completion_tokens=session.metrics.completion_tokens,
        ),
        input_rate,
        output_rate,
    )
    yield _event(
        "session_completed",
        "done",
        "Sidang selesai",
        {"session": session},
    )


def run_session(
    agenda: Agenda,
    config: PipelineConfig | None = None,
    *,
    roster: list[Member] | None = None,
    llm_factory=None,
) -> Iterator[PipelineEvent]:
    """Run one full session, preserving partial data on unexpected errors."""
    holder: dict = {}
    try:
        yield from _run_session_impl(
            agenda,
            config,
            roster=roster,
            llm_factory=llm_factory,
            session_holder=holder,
        )
    except Exception as exc:  # noqa: BLE001 - convert into a final event
        session = holder.get("session")
        if session is None:
            raise
        session.status = "error"
        session.error = f"Sidang gagal: {exc}"
        yield _event("error", "", session.error)
        yield _event(
            "session_completed",
            "done",
            "Sidang gagal",
            {"session": session},
        )
