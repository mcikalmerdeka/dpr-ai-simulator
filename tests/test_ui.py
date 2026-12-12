"""Shared UI helper tests."""

from __future__ import annotations

from dpr_sim.domain import Absorption
from dpr_sim.ui import initials, stance_counts


def test_initials():
    assert initials("Raka Pradana") == "RP"
    assert initials("Sri") == "S"
    assert initials("") == "?"


def test_stance_counts():
    rows = [
        Absorption(
            member_id=index,
            relevance="Tinggi",
            stance=stance,
            constituency_impact="x",
            key_points=["a", "b"],
            critical_question="q",
            internal_notes="n",
            opening_statement="o",
        )
        for index, stance in enumerate(
            ["Mendukung", "Menolak", "Menolak", "Netral"], start=1
        )
    ]
    assert stance_counts(rows) == {
        "Mendukung": 1,
        "Menolak": 2,
        "Netral": 1,
        "Mengkritisi": 0,
    }
