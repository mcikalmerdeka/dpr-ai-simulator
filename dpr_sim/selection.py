"""BAM routing, committee selection, and debate-speaker selection."""

from __future__ import annotations

import hashlib
import random

from .commissions import route_category
from .config import MAX_DEBATERS, MAX_PARTICIPANTS, MIN_PARTICIPANTS
from .domain import Absorption, Agenda, Committee, Member, Participant, Routing
from .roster import load_provinces


class SelectionError(ValueError):
    """Raised when a committee cannot be selected as requested."""


def build_routing(agenda: Agenda) -> Routing:
    """Map the agenda to its primary and secondary commissions."""
    province_names = {province.name for province in load_provinces()}
    if agenda.province not in province_names:
        raise SelectionError(f"Provinsi '{agenda.province}' tidak dikenal.")
    route = route_category(agenda.category)
    primary = route[0]
    secondary = route[1] if len(route) > 1 else None
    rationale = (
        f"BAM memetakan '{agenda.category}' dari {agenda.province} ke {primary}"
    )
    if secondary:
        rationale += f", dengan lintasan lintas bidang ke {secondary}"
    rationale += f". Prioritas: {agenda.priority}."
    return Routing(
        primary_commission=primary,
        secondary_commission=secondary,
        rationale=rationale,
    )


def _rng_for(agenda: Agenda, participants: int, seed: int | None) -> random.Random:
    material = (
        f"{agenda.content}|{agenda.category}|{agenda.province}|{agenda.priority}|"
        f"{participants}|{seed if seed is not None else 0}"
    )
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _score(member: Member, chair: Member, agenda: Agenda, routing: Routing) -> int:
    score = 0
    if member.commission == routing.primary_commission:
        score += 5
    if routing.secondary_commission and member.commission == routing.secondary_commission:
        score += 2
    if member.province == agenda.province:
        score += 4
    if member.coalition != chair.coalition:
        score += 2
    if agenda.category in member.expertise:
        score += 2
    if member.role in {"Wakil Ketua", "Sekretaris"}:
        score += 1
    return score


def primary_target(participants: int) -> int:
    """Primary-commission floor, scaled so small committees stay feasible.

    With 6 seats, 4 primary + 2 province + 1 secondary would need 7 seats, so
    the primary floor is 3. From 7 seats upward it is 4.
    """
    return max(2, min(4, participants - 3))


def _targets(participants: int, routing: Routing) -> dict[str, int]:
    return {
        "women": 2,
        "expertise": 2,
        "province": 2,
        "primary": primary_target(participants),
        "secondary": 1 if routing.secondary_commission else 0,
    }


def _count_values(
    selected: list[Member],
    chair: Member,
    agenda: Agenda,
    routing: Routing,
) -> dict[str, int]:
    everyone = [chair, *selected]
    return {
        "women": sum(1 for member in everyone if member.gender == "P"),
        "expertise": sum(1 for member in everyone if agenda.category in member.expertise),
        "province": sum(1 for member in everyone if member.province == agenda.province),
        "primary": sum(
            1 for member in everyone if member.commission == routing.primary_commission
        ),
        "secondary": (
            sum(
                1
                for member in everyone
                if routing.secondary_commission
                and member.commission == routing.secondary_commission
            )
            if routing.secondary_commission
            else 0
        ),
        "government": sum(1 for member in everyone if member.coalition == "Pemerintah"),
        "opposition": sum(1 for member in everyone if member.coalition == "Oposisi"),
    }


def _satisfies(member: Member, requirement: str, agenda: Agenda, routing: Routing) -> bool:
    if requirement == "women":
        return member.gender == "P"
    if requirement == "expertise":
        return agenda.category in member.expertise
    if requirement == "province":
        return member.province == agenda.province
    if requirement == "primary":
        return member.commission == routing.primary_commission
    if requirement == "secondary":
        return bool(
            routing.secondary_commission
            and member.commission == routing.secondary_commission
        )
    return False


_REQUIREMENT_WEIGHTS = {
    "province": 1000,
    "secondary": 600,
    "women": 200,
    "expertise": 150,
    "primary": 100,
}


def _greedy_fill(
    pools: dict[str, list[Member]],
    quotas: dict[str, int],
    chair: Member,
    agenda: Agenda,
    routing: Routing,
    targets: dict[str, int],
    tie_break: dict[int, float],
) -> list[Member]:
    """Fill each coalition's quota, prioritising scarce guarantees first."""
    selected: list[Member] = []
    for coalition in ("Pemerintah", "Oposisi"):
        for _ in range(quotas[coalition]):
            counts = _count_values(selected, chair, agenda, routing)
            missing = {
                requirement
                for requirement, target in targets.items()
                if counts[requirement] < target
            }
            selected_ids = {member.id for member in selected}
            available = [member for member in pools[coalition] if member.id not in selected_ids]
            if not available:
                break

            def key(member: Member) -> tuple:
                helped = sum(
                    _REQUIREMENT_WEIGHTS[requirement]
                    for requirement in missing
                    if _satisfies(member, requirement, agenda, routing)
                )
                return (
                    -(helped + _score(member, chair, agenda, routing)),
                    tie_break[member.id],
                )

            selected.append(min(available, key=key))
    return selected


def _repair_guarantees(
    selected: list[Member],
    chair: Member,
    pools: dict[str, list[Member]],
    agenda: Agenda,
    routing: Routing,
    participants: int,
    tie_break: dict[int, float],
) -> list[Member]:
    """Progress-aware single-swap repair: never regress a satisfied target."""
    targets = _targets(participants, routing)
    for _ in range(40):
        counts = _count_values(selected, chair, agenda, routing)
        missing = [
            requirement
            for requirement, target in targets.items()
            if counts[requirement] < target
        ]
        if not missing:
            return selected

        target = missing[0]
        selected_ids = {member.id for member in selected} | {chair.id}
        improved = False

        for index in range(len(selected) - 1, -1, -1):
            victim = selected[index]
            if _satisfies(victim, target, agenda, routing):
                continue
            candidates = [
                member
                for member in pools[victim.coalition]
                if member.id not in selected_ids
                and _satisfies(member, target, agenda, routing)
            ]
            candidates.sort(
                key=lambda member: (
                    -_score(member, chair, agenda, routing),
                    tie_break[member.id],
                )
            )
            for candidate in candidates:
                trial = [*selected[:index], *selected[index + 1 :], candidate]
                trial_counts = _count_values(trial, chair, agenda, routing)
                if all(
                    trial_counts[requirement] >= targets[requirement]
                    for requirement in targets
                ) and trial_counts[target] > counts[target]:
                    selected = trial
                    improved = True
                    break
            if improved:
                break

        if not improved:
            break
    return selected


def _selection_reason(
    member: Member,
    agenda: Agenda,
    routing: Routing,
    chair: Member,
) -> str:
    reasons = [f"Fraksi {member.faction} · {member.coalition}"]
    if member.commission == routing.primary_commission:
        reasons.append(f"Komisi utama {member.commission}")
    elif routing.secondary_commission and member.commission == routing.secondary_commission:
        reasons.append(f"Lintas bidang {member.commission}")
    else:
        reasons.append(f"Komisi {member.commission}")
    if member.province == agenda.province:
        reasons.append(f"Konstituen {member.dapil}")
    if agenda.category in member.expertise:
        reasons.append(f"Keahlian {agenda.category}")
    if member.gender == "P":
        reasons.append("Keseimbangan gender")
    if member.coalition != chair.coalition:
        reasons.append("Suara pembanding koalisi")
    return " · ".join(reasons)


def _order_selected(
    selected: list[Member],
    chair: Member,
    agenda: Agenda,
    routing: Routing,
    tie_break: dict[int, float],
) -> list[Member]:
    government = [member for member in selected if member.coalition == "Pemerintah"]
    opposition = [member for member in selected if member.coalition == "Oposisi"]
    for group in (government, opposition):
        group.sort(
            key=lambda member: (
                member.province != agenda.province,
                -_score(member, chair, agenda, routing),
                tie_break[member.id],
            )
        )

    ordered: list[Member] = []
    start_with_opposition = chair.coalition == "Pemerintah"
    while government or opposition:
        if start_with_opposition and opposition:
            ordered.append(opposition.pop(0))
        if government:
            ordered.append(government.pop(0))
        if not start_with_opposition and opposition:
            ordered.append(opposition.pop(0))
    return ordered


def select_committee(
    roster: list[Member],
    agenda: Agenda,
    participants: int = 9,
    seed: int | None = None,
) -> Committee:
    """Select a guaranteed-balanced committee for one agenda."""
    if not MIN_PARTICIPANTS <= participants <= MAX_PARTICIPANTS:
        raise SelectionError(
            f"Jumlah peserta harus antara {MIN_PARTICIPANTS} dan {MAX_PARTICIPANTS}."
        )
    if not roster:
        raise SelectionError("Roster kosong.")

    routing = build_routing(agenda)
    primary_members = [
        member for member in roster if member.commission == routing.primary_commission
    ]
    chair_pool = [member for member in primary_members if member.role == "Ketua"]
    if not chair_pool:
        raise SelectionError(f"Komisi {routing.primary_commission} tidak memiliki ketua.")
    chair = min(chair_pool, key=lambda member: member.id)

    rng = _rng_for(agenda, participants, seed)
    candidates = [member for member in roster if member.id != chair.id]
    tie_break = {member.id: rng.random() for member in candidates}

    def order_key(member: Member) -> tuple:
        return (-_score(member, chair, agenda, routing), tie_break[member.id])

    pools = {
        "Pemerintah": sorted(
            (member for member in candidates if member.coalition == "Pemerintah"),
            key=order_key,
        ),
        "Oposisi": sorted(
            (member for member in candidates if member.coalition == "Oposisi"),
            key=order_key,
        ),
    }

    needed = participants - 1
    government_target = max(1, round(participants * 0.6))
    opposition_target = participants - government_target
    government_needed = government_target - (
        1 if chair.coalition == "Pemerintah" else 0
    )
    opposition_needed = opposition_target - (1 if chair.coalition == "Oposisi" else 0)
    government_needed = max(0, min(government_needed, len(pools["Pemerintah"])))
    opposition_needed = max(0, min(opposition_needed, len(pools["Oposisi"])))

    while government_needed + opposition_needed < needed:
        if len(pools["Pemerintah"]) > government_needed:
            government_needed += 1
        elif len(pools["Oposisi"]) > opposition_needed:
            opposition_needed += 1
        else:
            break

    quotas = {"Pemerintah": government_needed, "Oposisi": opposition_needed}
    selected = _greedy_fill(
        pools,
        quotas,
        chair,
        agenda,
        routing,
        _targets(participants, routing),
        tie_break,
    )

    while len(selected) < needed:
        selected_ids = {member.id for member in selected}
        available = [member for member in candidates if member.id not in selected_ids]
        if not available:
            break
        selected.append(min(available, key=order_key))

    selected = _repair_guarantees(
        selected,
        chair,
        pools,
        agenda,
        routing,
        participants,
        tie_break,
    )
    ordered = _order_selected(selected, chair, agenda, routing, tie_break)

    counts = _count_values(ordered, chair, agenda, routing)
    targets = _targets(participants, routing)
    unmet = [
        requirement
        for requirement, target in targets.items()
        if counts[requirement] < target
    ]
    rationale = (
        f"BAM mengirim agenda ke {routing.primary_commission}. "
        f"Komite {participants} orang: {counts['women']} perempuan, "
        f"{counts['government']} pemerintah / {counts['opposition']} oposisi, "
        f"{counts['province']} dari {agenda.province}, "
        f"{counts['expertise']} dengan keahlian {agenda.category}, "
        f"{counts['primary']} dari {routing.primary_commission}"
    )
    if routing.secondary_commission:
        rationale += f", {counts['secondary']} dari {routing.secondary_commission}"
    rationale += "."
    if unmet:
        rationale += f" Catatan: target belum terpenuhi: {', '.join(unmet)}."

    return Committee(
        participants=[
            Participant(
                member_id=chair.id,
                is_chair=True,
                selection_reason=f"Ketua {chair.commission} (moderator)",
            ),
            *[
                Participant(
                    member_id=member.id,
                    is_chair=False,
                    selection_reason=_selection_reason(member, agenda, routing, chair),
                )
                for member in ordered
            ],
        ],
        rationale=rationale,
    )


def _relevance_rank(absorption: Absorption) -> int:
    return {"Tinggi": 3, "Sedang": 2, "Rendah": 1}.get(absorption.relevance, 0)


def _stance_rank(absorption: Absorption) -> int:
    return {"Menolak": 3, "Mengkritisi": 2, "Netral": 1, "Mendukung": 0}.get(
        absorption.stance, 0
    )


def select_debate_speakers(
    committee: Committee,
    absorptions: list[Absorption],
    agenda: Agenda,
    members: list[Member],
    max_speakers: int = MAX_DEBATERS,
) -> list[int]:
    """Pick debaters that maximise disagreement without repeating anyone."""
    by_id = {member.id: member for member in members}
    chair_id = committee.chair_id
    available = [
        absorption
        for absorption in absorptions
        if absorption.error is None and absorption.member_id != chair_id
    ]
    if len(available) <= 2:
        return [absorption.member_id for absorption in available[:max_speakers]]

    selected: list[int] = []

    def add(absorption: Absorption | None) -> None:
        if absorption and absorption.member_id not in selected:
            selected.append(absorption.member_id)

    critics = sorted(
        (a for a in available if a.stance in {"Menolak", "Mengkritisi"}),
        key=lambda a: (-_relevance_rank(a), -_stance_rank(a), a.member_id),
    )
    supporters = sorted(
        (a for a in available if a.stance == "Mendukung"),
        key=lambda a: (-_relevance_rank(a), a.member_id),
    )
    province = sorted(
        (a for a in available if by_id[a.member_id].province == agenda.province),
        key=lambda a: (-_relevance_rank(a), a.member_id),
    )
    challengers = sorted(
        (
            a
            for a in available
            if by_id[a.member_id].coalition != by_id[chair_id].coalition
        ),
        key=lambda a: (-_relevance_rank(a), a.member_id),
    )
    fill = sorted(
        available,
        key=lambda a: (
            by_id[a.member_id].faction,
            -(agenda.category in by_id[a.member_id].expertise),
            a.member_id,
        ),
    )

    for pool in (critics, supporters, province, challengers, fill):
        if len(selected) >= max_speakers:
            break
        add(pool[0] if pool else None)

    for absorption in fill:
        if len(selected) >= max_speakers:
            break
        add(absorption)

    return selected[:max_speakers]


def estimate_calls(participants: int, rounds: int, max_debaters: int = MAX_DEBATERS) -> int:
    """Estimate model calls for a session with the given settings."""
    if rounds <= 1:
        return participants + 5
    return participants + 5 + min(max_debaters, participants - 1)
