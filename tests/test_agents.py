"""Structured-output agent tests."""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from dpr_sim.agents import (
    absorb_member,
    debate_turn,
    follow_up,
    invoke_structured_async,
)
from dpr_sim.domain import (
    AbsorptionDraft,
    Agenda,
    Briefing,
    Decision,
    FollowUp,
    Member,
    Routing,
    Statement,
    StatementDraft,
)


class Out(BaseModel):
    value: str


class FakeStructured:
    def __init__(self, responses):
        self.responses = list(responses)

    async def ainvoke(self, messages):
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class FakeModel:
    def __init__(self, responses):
        self.responses = responses

    def with_structured_output(self, schema, include_raw=True):
        return FakeStructured(self.responses)


def raw_message() -> AIMessage:
    return AIMessage(
        content="",
        usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
    )


def structured(parsed) -> dict:
    return {"raw": raw_message(), "parsed": parsed, "parsing_error": None}


def failed_parse() -> dict:
    return {"raw": raw_message(), "parsed": None, "parsing_error": ValueError("bad")}


@pytest.mark.asyncio
async def test_invoke_structured_parses_and_counts_tokens():
    result = await invoke_structured_async(
        FakeModel([structured(Out(value="ok"))]),
        [HumanMessage(content="x")],
        Out,
    )
    assert result.value == Out(value="ok")
    assert result.usage.calls == 1
    assert result.usage.total_tokens == 15


@pytest.mark.asyncio
async def test_invoke_structured_retries_once_on_parse_error():
    result = await invoke_structured_async(
        FakeModel([failed_parse(), structured(Out(value="fixed"))]),
        [HumanMessage(content="x")],
        Out,
    )
    assert result.value == Out(value="fixed")
    assert result.usage.calls == 2


@pytest.mark.asyncio
async def test_invoke_structured_returns_error_after_retries():
    result = await invoke_structured_async(
        FakeModel([failed_parse(), failed_parse()]),
        [HumanMessage(content="x")],
        Out,
    )
    assert result.value is None
    assert result.error and "parse" in result.error.lower()


def member() -> Member:
    return Member(
        id=1,
        name="Raka Pradana",
        gender="L",
        age=44,
        faction="Gerindra",
        coalition="Pemerintah",
        commission="Komisi V",
        role="Anggota",
        dapil="Jawa Barat I",
        province="Jawa Barat",
        education="S1 Teknik Sipil",
        prior_career="Konsultan infrastruktur",
        expertise=["Infrastruktur", "Lingkungan"],
        communication_style="tegas dan berbasis data",
        signature_issue="infrastruktur pesisir",
    )


def agenda() -> Agenda:
    return Agenda(
        content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
        category="Infrastruktur",
        province="DKI Jakarta",
    )


@pytest.mark.asyncio
async def test_absorb_member_attaches_member_id():
    draft = AbsorptionDraft(
        relevance="Tinggi",
        stance="Menolak",
        constituency_impact="Warga terdampak.",
        key_points=["a", "b"],
        critical_question="Apa status tanggul?",
        internal_notes="n",
        opening_statement="o",
    )
    result = await absorb_member(
        FakeModel([structured(draft)]),
        member(),
        agenda(),
        Routing(primary_commission="Komisi V", rationale="x"),
        None,
    )
    assert result.value is not None
    assert result.value.member_id == 1
    assert result.value.stance == "Menolak"


@pytest.mark.asyncio
async def test_debate_turn_resolves_responds_to_name():
    other = member().model_copy(update={"id": 2, "name": "Sari Setiawan"})
    draft = StatementDraft(
        kind="Sanggahan",
        responds_to_name="Sari Setiawan",
        text="Saya menanggapi Sari: data drainase perlu dibuka.",
    )
    result = await debate_turn(
        FakeModel([structured(draft)]),
        member(),
        agenda(),
        Briefing(themes=[], tensions=[], unanswered_questions=[], suggested_focus="x"),
        [Statement(member_id=2, round=1, kind="Pernyataan", text="Drainase gagal.")],
        2,
        [member(), other],
    )
    assert result.value is not None
    assert result.value.responds_to == 2
    assert result.value.kind == "Sanggahan"


@pytest.mark.asyncio
async def test_debate_turn_does_not_guess_ambiguous_first_name():
    first = member().model_copy(update={"id": 2, "name": "Joko Latuconsina Rapa"})
    second = member().model_copy(update={"id": 3, "name": "Joko Marpaung Tangdilintin"})
    draft = StatementDraft(
        kind="Sanggahan",
        responds_to_name="Joko",
        text="Saya menanggapi, tetapi nama itu ambigu.",
    )
    result = await debate_turn(
        FakeModel([structured(draft)]),
        member(),
        agenda(),
        Briefing(themes=[], tensions=[], unanswered_questions=[], suggested_focus="x"),
        [
            Statement(member_id=2, round=1, kind="Pernyataan", text="Pernyataan satu."),
            Statement(member_id=3, round=1, kind="Pernyataan", text="Pernyataan dua."),
        ],
        2,
        [member(), first, second],
    )
    assert result.value is not None
    assert result.value.responds_to is None


@pytest.mark.asyncio
async def test_follow_up_sets_disclaimer():
    parsed = FollowUp(
        mechanism="RDP",
        steps=["Panggil PUPR"],
        timeline="3 bulan",
        success_indicators=["tanggul"],
        budget_range="Rp 1-2 miliar",
        budget_assumptions=["harga pasar"],
        funding_sources=["APBN"],
        stakeholders=["PUPR"],
        risks=["cuaca"],
        disclaimer="model wrote this",
    )
    result = await follow_up(
        FakeModel([structured(parsed)]),
        member(),
        agenda(),
        Decision(
            consensus="Mayoritas",
            consensus_basis="Empat mendukung, satu menolak.",
            summary="s",
            agreed_points=["a"],
            unresolved_issues=[],
            minority_notes="",
            faction_positions={},
        ),
        [],
        [member()],
    )
    assert result.value is not None
    assert result.value.disclaimer == "Estimasi indikatif, bukan angka resmi."
