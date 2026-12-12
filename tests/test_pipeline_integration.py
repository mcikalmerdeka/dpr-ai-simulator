"""Integration test: real agents, fake structured model."""

from __future__ import annotations

from langchain_core.messages import AIMessage

from dpr_sim.domain import (
    AbsorptionDraft,
    Agenda,
    Briefing,
    ChairClosing,
    ChairOpening,
    DecisionDraft,
    FactionPosition,
    FollowUpDraft,
    StatementDraft,
    Verification,
)
from dpr_sim.pipeline import PipelineConfig, run_session
from dpr_sim.roster import build_roster


class FakeStructured:
    def __init__(self, schema):
        self.schema = schema

    async def ainvoke(self, messages):
        response = _response_for(self.schema)
        return {
            "raw": AIMessage(
                content="",
                usage_metadata={
                    "input_tokens": 10,
                    "output_tokens": 5,
                    "total_tokens": 15,
                },
            ),
            "parsed": response,
            "parsing_error": None,
        }


class SchemaFakeModel:
    def with_structured_output(self, schema, include_raw=True):
        return FakeStructured(schema)


def _response_for(schema):
    if schema is AbsorptionDraft:
        return AbsorptionDraft(
            relevance="Tinggi",
            stance="Menolak",
            constituency_impact="Warga terdampak.",
            key_points=["drainase", "pompa"],
            critical_question="Apa status pompa?",
            internal_notes="n",
            opening_statement="Saya menolak karena pompa tidak berfungsi.",
        )
    if schema is Briefing:
        return Briefing(
            themes=["infrastruktur"],
            tensions=["anggaran"],
            unanswered_questions=["status pompa"],
            suggested_focus="minta audit pompa",
        )
    if schema is ChairOpening:
        return ChairOpening(remarks="Sidang dibuka.")
    if schema is StatementDraft:
        return StatementDraft(
            kind="Sanggahan",
            responds_to_name="",
            text="Saya menanggapi: audit pompa harus dibuka.",
        )
    if schema is ChairClosing:
        return ChairClosing(
            summary="s",
            points_of_agreement=["audit"],
            points_of_disagreement=["anggaran"],
            instructions="draft",
        )
    if schema is DecisionDraft:
        return DecisionDraft(
            consensus="Mayoritas",
            consensus_basis="Lima mendukung audit, satu meminta kajian anggaran.",
            summary="Audit pompa.",
            agreed_points=["audit"],
            unresolved_issues=["anggaran"],
            minority_notes="",
            faction_positions=[FactionPosition(faction="PDI-P", position="Setuju")],
        )
    if schema is FollowUpDraft:
        return FollowUpDraft(
            mechanism="RDP",
            steps=["Panggil PUPR"],
            timeline="3 bulan",
            success_indicators=["pompa berfungsi"],
            budget_range="Rp 1-2 miliar",
            budget_assumptions=["harga pasar"],
            funding_sources=["APBN"],
            stakeholders=["PUPR"],
            risks=["cuaca"],
        )
    if schema is Verification:
        return Verification(
            decision_grounded=True,
            follow_up_appropriate=True,
            confidence=0.8,
            unsupported_claims=[],
            issues=[],
            notes="ok",
        )
    raise AssertionError(f"Unexpected schema: {schema}")


AGENDA = Agenda(
    content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
    category="Infrastruktur",
    province="DKI Jakarta",
)


def test_real_agents_run_through_the_pipeline():
    events = list(
        run_session(
            AGENDA,
            PipelineConfig(participants=6, rounds=2),
            roster=build_roster(),
            llm_factory=lambda effort: SchemaFakeModel(),
        )
    )
    session = events[-1].data["session"]
    assert session.status == "complete"
    assert len(session.absorptions) == 5
    assert session.briefing is not None
    assert session.chair_opening is not None
    assert len(session.statements) == 10  # 5 openings + 5 debate
    assert session.chair_closing is not None
    assert session.decision is not None
    assert session.follow_up is not None
    assert session.verification is not None
    assert session.metrics.total_calls == 16
