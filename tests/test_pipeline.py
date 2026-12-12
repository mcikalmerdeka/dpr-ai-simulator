"""Pipeline orchestration tests with fake agents."""

from __future__ import annotations

import pytest

from dpr_sim.agents import StageResult
from dpr_sim.domain import (
    Absorption,
    Agenda,
    Briefing,
    CallUsage,
    ChairClosing,
    ChairOpening,
    Decision,
    FollowUp,
    Statement,
    Verification,
)
from dpr_sim.models import MissingAPIKeyError
from dpr_sim.pipeline import PipelineConfig, run_session
from dpr_sim.roster import build_roster

AGENDA = Agenda(
    content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
    category="Infrastruktur",
    province="DKI Jakarta",
)


def usage() -> CallUsage:
    return CallUsage(
        calls=1,
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
        duration_ms=10,
    )


def fake_stages(monkeypatch):
    import dpr_sim.pipeline as pipeline

    async def absorb(llm, member, agenda, routing, commission):
        return StageResult(
            Absorption(
                member_id=member.id,
                relevance="Tinggi",
                stance="Menolak",
                constituency_impact="x",
                key_points=["a", "b"],
                critical_question="q",
                internal_notes="n",
                opening_statement="Pernyataan",
            ),
            usage(),
            None,
        )

    async def briefing(*args, **kwargs):
        return StageResult(
            Briefing(
                themes=["x"],
                tensions=["y"],
                unanswered_questions=["z"],
                suggested_focus="f",
            ),
            usage(),
            None,
        )

    async def opening(*args, **kwargs):
        return StageResult(ChairOpening(remarks="Sidang dibuka"), usage(), None)

    async def debate(*args, **kwargs):
        return StageResult(
            Statement(
                member_id=2,
                round=2,
                kind="Sanggahan",
                responds_to=1,
                text="Saya menanggapi",
            ),
            usage(),
            None,
        )

    async def closing(*args, **kwargs):
        return StageResult(
            ChairClosing(
                summary="s",
                points_of_agreement=["a"],
                points_of_disagreement=["b"],
                instructions="i",
            ),
            usage(),
            None,
        )

    async def decision(*args, **kwargs):
        return StageResult(
            Decision(
                consensus="Mayoritas",
                consensus_basis="Empat mendukung, satu menolak.",
                summary="s",
                agreed_points=["a"],
                unresolved_issues=[],
                minority_notes="",
                faction_positions={"Gerindra": "Setuju"},
            ),
            usage(),
            None,
        )

    async def followup(*args, **kwargs):
        return StageResult(
            FollowUp(
                mechanism="RDP",
                steps=["1"],
                timeline="3 bulan",
                success_indicators=["x"],
                budget_range="Rp 1-2 miliar",
                budget_assumptions=["asumsi"],
                funding_sources=["APBN"],
                stakeholders=["PUPR"],
                risks=["cuaca"],
            ),
            usage(),
            None,
        )

    async def verify(*args, **kwargs):
        return StageResult(
            Verification(
                decision_grounded=True,
                follow_up_appropriate=True,
                confidence=0.9,
                unsupported_claims=[],
                issues=[],
                notes="ok",
            ),
            usage(),
            None,
        )

    functions = {
        "absorb_member": absorb,
        "compile_briefing": briefing,
        "chair_open": opening,
        "debate_turn": debate,
        "chair_close": closing,
        "decide": decision,
        "follow_up": followup,
        "verify": verify,
    }
    for name, function in functions.items():
        monkeypatch.setattr(pipeline, name, function)


def test_pipeline_event_order_and_counts(monkeypatch):
    fake_stages(monkeypatch)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    types = [event.type for event in events]
    assert types[0] == "session_started"
    assert types[-1] == "session_completed"
    assert types.count("member_absorbed") == 8
    assert types.count("statement") == 14  # 8 openings + 6 debate
    council_session = events[-1].data["session"]
    assert council_session.status == "complete"
    assert council_session.metrics.total_calls == 20
    assert council_session.metrics.estimated_cost_usd is not None
    assert council_session.metrics.estimated_cost_usd > 0


def test_one_failed_member_does_not_kill_session(monkeypatch):
    fake_stages(monkeypatch)
    import dpr_sim.pipeline as pipeline

    original = pipeline.absorb_member
    calls = {"count": 0}

    async def flaky(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            return StageResult(None, CallUsage(calls=1), "boom")
        return await original(*args, **kwargs)

    monkeypatch.setattr(pipeline, "absorb_member", flaky)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    council_session = events[-1].data["session"]
    assert council_session.status == "complete"
    assert len(council_session.absorptions) == 8
    assert sum(1 for absorption in council_session.absorptions if absorption.error) == 1


def test_decision_failure_marks_session_error(monkeypatch):
    fake_stages(monkeypatch)
    import dpr_sim.pipeline as pipeline

    async def failed(*args, **kwargs):
        return StageResult(None, usage(), "provider down")

    monkeypatch.setattr(pipeline, "decide", failed)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    council_session = events[-1].data["session"]
    assert council_session.status == "error"
    assert "provider down" in (council_session.error or "")


def test_verification_failure_keeps_session_complete(monkeypatch):
    fake_stages(monkeypatch)
    import dpr_sim.pipeline as pipeline

    async def failed(*args, **kwargs):
        return StageResult(None, usage(), "verify down")

    monkeypatch.setattr(pipeline, "verify", failed)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    council_session = events[-1].data["session"]
    assert council_session.status == "complete"
    assert council_session.verification is None
    assert any(
        stage.stage == "verify" and stage.errors
        for stage in council_session.metrics.stages
    )


def test_followup_failure_marks_session_error(monkeypatch):
    fake_stages(monkeypatch)
    import dpr_sim.pipeline as pipeline

    async def failed(*args, **kwargs):
        return StageResult(None, usage(), "follow-up down")

    monkeypatch.setattr(pipeline, "follow_up", failed)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    council_session = events[-1].data["session"]
    assert council_session.status == "error"
    assert council_session.decision is not None
    assert "follow-up down" in (council_session.error or "")


def test_absorb_exception_is_contained(monkeypatch):
    fake_stages(monkeypatch)
    import dpr_sim.pipeline as pipeline

    original = pipeline.absorb_member
    calls = {"count": 0}

    async def raising(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("provider exploded")
        return await original(*args, **kwargs)

    monkeypatch.setattr(pipeline, "absorb_member", raising)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    council_session = events[-1].data["session"]
    assert council_session.status == "complete"
    assert len(council_session.absorptions) == 8
    assert sum(1 for absorption in council_session.absorptions if absorption.error) == 1


def test_unexpected_stage_exception_yields_partial_session(monkeypatch):
    fake_stages(monkeypatch)
    import dpr_sim.pipeline as pipeline

    async def boom(*args, **kwargs):
        raise RuntimeError("compile exploded")

    monkeypatch.setattr(pipeline, "compile_briefing", boom)
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=9, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: object(),
        )
    )
    assert events[-1].type == "session_completed"
    council_session = events[-1].data["session"]
    assert council_session.status == "error"
    assert "compile exploded" in (council_session.error or "")
    assert len(council_session.absorptions) == 8


def test_missing_key_raises_before_any_event(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(MissingAPIKeyError):
        next(
            run_session(
                AGENDA,
                PipelineConfig(),
                roster=build_roster(),
            )
        )


def test_effort_mapping(monkeypatch):
    fake_stages(monkeypatch)
    efforts = []

    def factory(effort):
        efforts.append(effort)
        return object()

    list(
        run_session(
            AGENDA,
            PipelineConfig(participants=6, rounds=1, effort="High"),
            roster=build_roster(),
            llm_factory=factory,
        )
    )
    assert set(efforts) == {"High", "Low"}
