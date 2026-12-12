"""BAM routing, committee selection, and debate-speaker tests."""

from __future__ import annotations

import pytest

from dpr_sim.commissions import CATEGORY_OPTIONS
from dpr_sim.domain import Absorption, Agenda
from dpr_sim.roster import build_roster, load_provinces
from dpr_sim.selection import (
    SelectionError,
    build_routing,
    estimate_calls,
    primary_target,
    select_committee,
    select_debate_speakers,
)

AGENDA = Agenda(
    content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
    category="Infrastruktur",
    province="DKI Jakarta",
    priority="Tinggi",
)


def test_routing():
    routing = build_routing(AGENDA)
    assert routing.primary_commission == "Komisi V"
    assert routing.secondary_commission is None
    assert routing.rationale


def test_committee_size_and_guarantees():
    roster = build_roster()
    committee = select_committee(roster, AGENDA, participants=9)
    assert len(committee.participants) == 9
    assert sum(p.is_chair for p in committee.participants) == 1
    selected = {
        member.id: member
        for member in roster
        if member.id in {participant.member_id for participant in committee.participants}
    }
    assert any(member.coalition == "Pemerintah" for member in selected.values())
    assert any(member.coalition == "Oposisi" for member in selected.values())
    assert sum(1 for member in selected.values() if member.gender == "P") >= 2
    assert sum(1 for member in selected.values() if AGENDA.category in member.expertise) >= 2
    assert any(member.province == AGENDA.province for member in selected.values())
    assert all(participant.selection_reason for participant in committee.participants)
    chair = selected[committee.chair_id]
    assert chair.role == "Ketua"
    assert chair.commission == "Komisi V"


def test_committee_is_deterministic_and_reseeds():
    roster = build_roster()
    first = select_committee(roster, AGENDA, seed=7)
    again = select_committee(roster, AGENDA, seed=7)
    other = select_committee(roster, AGENDA, seed=8)
    assert [p.member_id for p in first.participants] == [p.member_id for p in again.participants]
    assert [p.member_id for p in first.participants] != [p.member_id for p in other.participants]


def test_participant_bounds():
    roster = build_roster()
    with pytest.raises(SelectionError):
        select_committee(roster, AGENDA, participants=5)
    with pytest.raises(SelectionError):
        select_committee(roster, AGENDA, participants=13)


def test_unknown_province_raises():
    roster = build_roster()
    agenda = Agenda(
        content="Aspirasi pembangunan di wilayah yang tidak ada.",
        category="Infrastruktur",
        province="Atlantis",
    )
    with pytest.raises(SelectionError, match="Provinsi"):
        select_committee(roster, agenda)


def test_debate_speakers_include_critic_and_supporter():
    roster = build_roster()
    committee = select_committee(roster, AGENDA, participants=9)
    absorptions = [
        Absorption(
            member_id=participant.member_id,
            relevance="Tinggi",
            stance="Mendukung" if index % 2 else "Menolak",
            constituency_impact="x",
            key_points=["a", "b"],
            critical_question="q",
            internal_notes="n",
            opening_statement="o",
        )
        for index, participant in enumerate(committee.participants)
        if not participant.is_chair
    ]
    speakers = select_debate_speakers(committee, absorptions, AGENDA, roster, max_speakers=6)
    assert 2 <= len(speakers) <= 6
    assert len(set(speakers)) == len(speakers)
    by_id = {absorption.member_id: absorption for absorption in absorptions}
    assert any(by_id[speaker].stance in {"Menolak", "Mengkritisi"} for speaker in speakers)
    assert any(by_id[speaker].stance == "Mendukung" for speaker in speakers)


def test_estimate_calls_matches_spec():
    assert estimate_calls(9, 2) == 20
    assert estimate_calls(9, 1) == 14
    assert estimate_calls(12, 2) == 23


@pytest.mark.parametrize("category", CATEGORY_OPTIONS)
def test_guarantees_across_all_provinces_and_sizes(category):
    roster = build_roster()
    provinces = [province.name for province in load_provinces()]
    for province in provinces:
        for participants in (6, 7, 8, 9, 10, 11, 12):
            agenda = Agenda(
                content=f"Aspirasi {category} di {province} dengan data dan usulan warga.",
                category=category,
                province=province,
            )
            committee = select_committee(roster, agenda, participants=participants)
            selected = {
                member.id: member
                for member in roster
                if member.id in {p.member_id for p in committee.participants}
            }
            routing = build_routing(agenda)
            assert len(committee.participants) == participants
            assert sum(p.is_chair for p in committee.participants) == 1
            assert sum(1 for m in selected.values() if m.gender == "P") >= 2
            assert sum(1 for m in selected.values() if category in m.expertise) >= 2
            assert sum(1 for m in selected.values() if m.province == province) >= 2
            assert (
                sum(
                    1
                    for m in selected.values()
                    if m.commission == routing.primary_commission
                )
                >= primary_target(participants)
            )
            if routing.secondary_commission:
                assert any(
                    m.commission == routing.secondary_commission
                    for m in selected.values()
                )
            assert any(m.coalition == "Pemerintah" for m in selected.values())
            assert any(m.coalition == "Oposisi" for m in selected.values())
            assert all(p.selection_reason for p in committee.participants)
