"""Chamber seat layout tests."""

from __future__ import annotations

from dpr_sim.chamber import _CHAMBER_JS, ChamberSeat, layout_seats
from dpr_sim.roster import build_roster


def test_layout_has_580_unique_seats():
    roster = build_roster()
    seats = layout_seats(roster)
    assert len(seats) == 580
    assert len({(round(seat.x, 2), round(seat.y, 2)) for seat in seats}) == 580
    assert all(isinstance(seat, ChamberSeat) for seat in seats)
    assert {seat.id for seat in seats} == {member.id for member in roster}
    assert all(0 <= seat.x <= 600 and 0 <= seat.y <= 380 for seat in seats)


def test_flags_follow_ids():
    roster = build_roster()
    active = {roster[0].id, roster[1].id}
    seats = layout_seats(
        roster,
        active_ids=active,
        speaking_id=roster[0].id,
        selected_id=roster[1].id,
    )
    assert sum(seat.active for seat in seats) == 2
    assert sum(seat.speaking for seat in seats) == 1
    assert sum(seat.selected for seat in seats) == 1


def test_faction_colors_are_present():
    roster = build_roster()
    seats = layout_seats(roster)
    assert all(seat.color.startswith("#") for seat in seats)
    assert len({seat.color for seat in seats}) == 8


def test_component_uses_a_distinct_click_trigger():
    assert 'setTriggerValue("clicked"' in _CHAMBER_JS
    assert 'setTriggerValue("selected"' not in _CHAMBER_JS
    assert "interactive" in _CHAMBER_JS
