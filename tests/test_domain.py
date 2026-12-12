"""Domain model validation tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dpr_sim.domain import Agenda, Committee, Participant, Statement, Verification


def test_agenda_accepts_6000_chars_and_rejects_6001():
    Agenda(content="x" * 6000, category="Pendidikan", province="Jawa Barat")
    with pytest.raises(ValidationError):
        Agenda(content="x" * 6001, category="Pendidikan", province="Jawa Barat")


def test_agenda_title_is_first_line_truncated():
    agenda = Agenda(
        content="Banjir rob Jakarta Utara\n\nIsi panjang",
        category="Infrastruktur",
        province="DKI Jakarta",
    )
    assert agenda.title == "Banjir rob Jakarta Utara"


def test_committee_properties():
    committee = Committee(
        participants=[
            Participant(member_id=1, is_chair=True, selection_reason="Ketua"),
            Participant(member_id=2, is_chair=False, selection_reason="Komisi V"),
        ],
        rationale="test",
    )
    assert committee.chair_id == 1
    assert committee.member_ids == [2]


def test_statement_requires_known_kind():
    Statement(member_id=1, round=1, kind="Pernyataan", text="Halo")
    with pytest.raises(ValidationError):
        Statement(member_id=1, round=1, kind="Monolog", text="Halo")


def test_verification_separates_decision_and_followup():
    verification = Verification(
        decision_grounded=True,
        follow_up_appropriate=False,
        confidence=0.8,
        unsupported_claims=["klaim faktual"],
        issues=["usulan tidak diberi label"],
        notes="catatan",
    )
    assert verification.decision_grounded is True
    assert verification.follow_up_appropriate is False


def test_decision_requires_consensus_basis():
    from dpr_sim.domain import Decision

    decision = Decision(
        consensus="Mayoritas",
        consensus_basis="Tiga anggota mendukung, satu menolak.",
        summary="s",
        agreed_points=["a"],
        unresolved_issues=[],
        minority_notes="",
        faction_positions={"PDI-P": "Menolak"},
    )
    assert decision.consensus_basis.startswith("Tiga")
