"""Deterministic 580-member roster tests."""

from __future__ import annotations

from collections import Counter

from dpr_sim.roster import (
    build_roster,
    commission_member_counts,
    faction_seat_counts,
    get_member,
    roster_index,
    roster_stats,
)


def test_roster_is_exact_and_unique():
    members = build_roster()
    assert len(members) == 580
    assert len({m.id for m in members}) == 580
    assert len({m.name for m in members}) == 580
    counts = faction_seat_counts(members)
    assert counts == {
        "PDI-P": 110,
        "Golkar": 102,
        "Gerindra": 86,
        "NasDem": 69,
        "PKB": 68,
        "PKS": 53,
        "PAN": 48,
        "Demokrat": 44,
    }


def test_commissions_provinces_and_personas():
    members = build_roster()
    commission_counts = commission_member_counts(members)
    assert len(commission_counts) == 13
    assert all(40 <= count <= 50 for count in commission_counts.values())
    assert len({m.province for m in members}) == 38
    assert all(
        m.education and m.prior_career and m.communication_style and m.signature_issue
        for m in members
    )
    assert all(len(m.expertise) >= 2 for m in members)
    assert sum(1 for m in members if m.gender == "P") >= 100
    role_counts = Counter(m.role for m in members)
    assert role_counts["Ketua"] == 13
    assert role_counts["Wakil Ketua"] == 26
    assert role_counts["Sekretaris"] == 13


def test_roster_is_deterministic():
    assert [m.model_dump() for m in build_roster()] == [m.model_dump() for m in build_roster()]


def test_index_and_lookup():
    members = build_roster()
    assert get_member(members[0].id).name == members[0].name
    assert len(roster_index()) == 580
    assert roster_stats(members)["members"] == 580


def test_every_commission_has_every_faction():
    members = build_roster()
    by_commission: dict[str, set[str]] = {}
    for member in members:
        by_commission.setdefault(member.commission, set()).add(member.faction)
    assert all(len(factions) == 8 for factions in by_commission.values())
