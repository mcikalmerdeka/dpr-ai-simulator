"""The 580-seat hemicycle layout and its CCv2 component."""

from __future__ import annotations

import math

import streamlit as st
from pydantic import BaseModel

from .domain import Faction, Member
from .roster import load_factions

ROWS = 20
FIRST_ROW_SEATS = 10
ROW_STEP = 2
CENTER_X = 300.0
CENTER_Y = 350.0
INNER_RADIUS = 70.0
OUTER_RADIUS = 300.0
START_ANGLE = 200.0
END_ANGLE = 340.0
SEAT_RADIUS = 5.6


class ChamberSeat(BaseModel):
    """One seat in the hemicycle."""

    id: int
    x: float
    y: float
    r: float
    color: str
    active: bool = False
    speaking: bool = False
    selected: bool = False
    name: str
    faction: str
    commission: str
    role: str


def _row_counts() -> list[int]:
    return [FIRST_ROW_SEATS + ROW_STEP * row for row in range(ROWS)]


def layout_seats(
    members: list[Member],
    factions: list[Faction] | None = None,
    *,
    active_ids: set[int] | None = None,
    speaking_id: int | None = None,
    selected_id: int | None = None,
) -> list[ChamberSeat]:
    """Lay out every member on 20 concentric arcs, grouped by faction."""
    factions = factions or list(load_factions())
    faction_order = {faction.id: index for index, faction in enumerate(factions)}
    colors = {faction.id: faction.color for faction in factions}
    ordered = sorted(
        members,
        key=lambda member: (faction_order.get(member.faction, 99), member.id),
    )
    active = set(active_ids or ())

    positions: list[tuple[float, float]] = []
    for row, count in enumerate(_row_counts()):
        radius = INNER_RADIUS + (OUTER_RADIUS - INNER_RADIUS) * (row / max(1, ROWS - 1))
        for index in range(count):
            if count == 1:
                angle = (START_ANGLE + END_ANGLE) / 2
            else:
                angle = START_ANGLE + (END_ANGLE - START_ANGLE) * (index / (count - 1))
            radians = math.radians(angle)
            positions.append(
                (
                    round(CENTER_X + radius * math.cos(radians), 2),
                    round(CENTER_Y + radius * math.sin(radians), 2),
                )
            )

    seats: list[ChamberSeat] = []
    for member, (x, y) in zip(ordered, positions, strict=True):
        seats.append(
            ChamberSeat(
                id=member.id,
                x=x,
                y=y,
                r=SEAT_RADIUS,
                color=colors.get(member.faction, "#94A3B8"),
                active=member.id in active,
                speaking=member.id == speaking_id,
                selected=member.id == selected_id,
                name=member.name,
                faction=member.faction,
                commission=member.commission,
                role=member.role,
            )
        )
    return seats


_CHAMBER_HTML = """
<div id="chamber-root" aria-live="polite"></div>
"""

_CHAMBER_CSS = """
#chamber-root {
  width: 100%;
  color: var(--st-text-color);
  font-family: var(--st-font);
}
.chamber-svg {
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
}
.seat {
  cursor: pointer;
  stroke: color-mix(in srgb, var(--st-background-color) 70%, transparent);
  stroke-width: 1;
  transition: transform 120ms ease, stroke-width 120ms ease, opacity 120ms ease;
  transform-box: fill-box;
  transform-origin: center;
}
.seat:hover {
  stroke: var(--st-text-color);
  stroke-width: 2.4;
  transform: scale(1.35);
}
.seat.active {
  stroke: var(--st-text-color);
  stroke-width: 2.2;
}
.seat.selected {
  stroke: var(--st-primary-color);
  stroke-width: 3;
}
.seat.speaking {
  animation: chamber-pulse 1.15s ease-in-out infinite;
}
@keyframes chamber-pulse {
  0%, 100% { stroke-width: 2; opacity: 1; }
  50% { stroke-width: 4; opacity: 0.65; }
}
@media (prefers-reduced-motion: reduce) {
  .seat { transition: none; }
  .seat.speaking { animation: none; stroke-width: 4; }
}
"""

_CHAMBER_JS = """
export default function (component) {
  const { parentElement, data, setStateValue, setTriggerValue } = component
  const root = parentElement.querySelector("#chamber-root")
  if (!root) return

  const seats = data?.seats ?? []
  const svgNs = "http://www.w3.org/2000/svg"
  root.replaceChildren()

  const svg = document.createElementNS(svgNs, "svg")
  svg.setAttribute("viewBox", "0 0 600 380")
  svg.setAttribute("class", "chamber-svg")
  svg.setAttribute("role", "group")
  svg.setAttribute("aria-label", "Denah 580 kursi DPR")

  const interactive = data?.interactive !== false
  for (const seat of seats) {
    const circle = document.createElementNS(svgNs, "circle")
    circle.setAttribute("cx", String(seat.x))
    circle.setAttribute("cy", String(seat.y))
    circle.setAttribute("r", String(seat.r))
    circle.setAttribute("fill", seat.color)
    const classes = ["seat"]
    if (seat.active) classes.push("active")
    if (seat.speaking) classes.push("speaking")
    if (seat.selected) classes.push("selected")
    circle.setAttribute("class", classes.join(" "))
    circle.setAttribute("tabindex", "0")
    circle.setAttribute("role", "button")
    circle.setAttribute(
      "aria-label",
      `${seat.name}, ${seat.faction}, ${seat.commission}`
    )

    const title = document.createElementNS(svgNs, "title")
    title.textContent = `${seat.name} — ${seat.faction} — ${seat.commission} (${seat.role})`
    circle.appendChild(title)

    const select = () => {
      if (!interactive) return
      setStateValue("selected", seat.id)
      setTriggerValue("clicked", seat.id)
    }
    circle.addEventListener("click", select)
    circle.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault()
        select()
      }
    })
    svg.appendChild(circle)
  }

  root.appendChild(svg)
  return () => root.replaceChildren()
}
"""

_CHAMBER_COMPONENT = st.components.v2.component(
    "dpr_chamber",
    html=_CHAMBER_HTML,
    css=_CHAMBER_CSS,
    js=_CHAMBER_JS,
)


def render_chamber(
    members: list[Member],
    factions: list[Faction] | None = None,
    *,
    active_ids: set[int] | None = None,
    speaking_id: int | None = None,
    selected_id: int | None = None,
    key: str = "chamber",
    interactive: bool = True,
) -> int | None:
    """Mount the chamber and return the clicked member ID, if any."""
    seats = layout_seats(
        members,
        factions,
        active_ids=active_ids,
        speaking_id=speaking_id,
        selected_id=selected_id,
    )
    result = _CHAMBER_COMPONENT(
        key=key,
        data={
            "seats": [seat.model_dump() for seat in seats],
            "selected": selected_id,
            "interactive": interactive,
        },
        on_selected_change=lambda: None,
        on_clicked_change=lambda: None,
    )
    clicked = getattr(result, "clicked", None)
    if clicked is None:
        state = st.session_state.get(key, {})
        if isinstance(state, dict):
            clicked = state.get("clicked")
    try:
        return int(clicked) if clicked is not None else None
    except (TypeError, ValueError):
        return None
