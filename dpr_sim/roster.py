"""Deterministic generation of the fictional 580-member DPR roster."""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache

from .commissions import commission_by_id, load_commissions
from .config import DATA_DIR
from .domain import Dapil, Faction, Member, Province

DEFAULT_SEED = 20241211


class RosterError(ValueError):
    """Raised when the generated roster violates a data invariant."""


@dataclass(frozen=True)
class NameBank:
    male_first: tuple[str, ...]
    female_first: tuple[str, ...]
    middle: tuple[str, ...]
    last: tuple[str, ...]


EDUCATION = (
    "S1 Hukum",
    "S1 Ekonomi",
    "S1 Teknik Sipil",
    "S1 Teknik Industri",
    "S1 Kedokteran",
    "S1 Pendidikan",
    "S1 Pertanian",
    "S1 Ilmu Komunikasi",
    "S1 Administrasi Publik",
    "S1 Hubungan Internasional",
    "S1 Akuntansi",
    "S1 Sistem Informasi",
    "S1 Sosiologi",
    "S2 Kebijakan Publik",
    "S2 Manajemen",
    "S2 Ilmu Politik",
    "S2 Teknik Lingkungan",
    "S3 Ekonomi Pembangunan",
    "S3 Pendidikan",
    "S3 Hukum",
)

CAREERS = (
    "Advokat",
    "Dosen",
    "Dokter",
    "Pengusaha",
    "Konsultan",
    "Aktivis NGO",
    "Jurnalis",
    "Birokrat",
    "Guru",
    "Petani",
    "Nelayan",
    "Arsitek",
    "Insinyur",
    "Analis Kebijakan",
    "Praktisi teknologi",
    "Perwira TNI/Polri purnawirawan",
    "Tokoh pesantren",
)

STYLES = (
    "tegas dan ringkas",
    "santun tetapi bersudut data",
    "retoris dan argumentatif",
    "tenang dan analitis",
    "hangat dan merakyat",
    "lugas dan langsung",
    "diplomatis dan kompromis",
    "kritis dan tajam",
    "teknis dan terukur",
    "bernarasi dan persuasif",
)

CHAIR_FACTIONS = (
    "PDI-P",
    "Golkar",
    "Gerindra",
    "NasDem",
    "PKB",
    "PKS",
    "PAN",
    "Demokrat",
    "PDI-P",
    "Golkar",
    "Gerindra",
    "NasDem",
    "PKB",
)

BLOCKED_NAMES = frozenset(
    {
        "prabowo subianto",
        "megawati soekarnoputri",
        "anies baswedan",
        "ganjar pranowo",
        "ridwan kamil",
        "susi pudjiastuti",
        "fadli zon",
        "ahmad muzani",
        "puan maharani",
        "bambang soesatyo",
        "sri mulyani",
        "erick thohir",
        "sandiaga uno",
    }
)

_ROMAN = (
    "I",
    "II",
    "III",
    "IV",
    "V",
    "VI",
    "VII",
    "VIII",
    "IX",
    "X",
    "XI",
    "XII",
)


def _load_json(name: str):
    path = DATA_DIR / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RosterError(f"Data file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RosterError(f"Data file is not valid JSON: {path}") from exc


@lru_cache(maxsize=1)
def load_factions() -> tuple[Faction, ...]:
    return tuple(Faction(**entry) for entry in _load_json("factions.json"))


@lru_cache(maxsize=1)
def load_provinces() -> tuple[Province, ...]:
    return tuple(Province(**entry) for entry in _load_json("provinces.json"))


@lru_cache(maxsize=1)
def load_name_bank() -> NameBank:
    payload = _load_json("name_bank.json")
    return NameBank(
        male_first=tuple(payload["male_first"]),
        female_first=tuple(payload["female_first"]),
        middle=tuple(payload["middle"]),
        last=tuple(payload["last"]),
    )


def _roman(index: int) -> str:
    return _ROMAN[index] if index < len(_ROMAN) else str(index + 1)


def _dapil_plan(province: Province) -> list[Dapil]:
    if province.dapils:
        return list(province.dapils)
    base, remainder = divmod(province.seats, province.dapil_count)
    return [
        Dapil(
            name=f"{province.name} {_roman(index)}",
            seats=base + (1 if index < remainder else 0),
        )
        for index in range(province.dapil_count)
    ]


def _commission_slots(factions: tuple[Faction, ...]) -> dict[str, list[str]]:
    commissions = load_commissions()
    commission_ids = [commission.id for commission in commissions]
    counts = {commission_id: 0 for commission_id in commission_ids}
    slots: dict[str, list[str]] = {}

    for faction in factions:
        base, _ = divmod(faction.seats, len(commission_ids))
        for commission_id in commission_ids:
            counts[commission_id] += base
        slots[faction.id] = [commission_id for commission_id in commission_ids] * base

    for faction_index, faction in enumerate(factions):
        _, remainder = divmod(faction.seats, len(commission_ids))
        for _ in range(remainder):
            commission_id = min(
                commission_ids,
                key=lambda cid: (counts[cid], (commission_ids.index(cid) - faction_index) % 13),
            )
            counts[commission_id] += 1
            slots[faction.id].append(commission_id)

    for faction in factions:
        random.Random(DEFAULT_SEED + 100 + factions.index(faction)).shuffle(slots[faction.id])
    return slots


def _assign_roles(rows: list[dict]) -> None:
    commissions = load_commissions()
    faction_seats = {faction.id: faction.seats for faction in load_factions()}
    by_commission: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_commission[row["commission"]].append(row)

    for index, commission in enumerate(commissions):
        members = by_commission[commission.id]
        chair_faction = CHAIR_FACTIONS[index]
        chair_pool = [row for row in members if row["faction"] == chair_faction]
        if not chair_pool:
            chair_pool = sorted(members, key=lambda row: (-faction_seats[row["faction"]], row["id"]))
        chair = min(chair_pool, key=lambda row: row["id"])
        chair["role"] = "Ketua"

        remaining = [row for row in members if row is not chair]
        distinct_factions = sorted(
            {row["faction"] for row in remaining},
            key=lambda faction: (-faction_seats[faction], faction),
        )
        leadership_factions = [faction for faction in distinct_factions if faction != chair_faction]
        vice_factions = leadership_factions[:2]
        secretary_faction = leadership_factions[2] if len(leadership_factions) > 2 else None

        for faction in vice_factions:
            candidate = min((row for row in remaining if row["faction"] == faction), key=lambda r: r["id"])
            candidate["role"] = "Wakil Ketua"

        if secretary_faction:
            candidate = min(
                (row for row in remaining if row["faction"] == secretary_faction),
                key=lambda r: r["id"],
            )
            candidate["role"] = "Sekretaris"


def _unique_name(rng: random.Random, bank: NameBank, gender: str, used: set[str]) -> str:
    pool = bank.female_first if gender == "P" else bank.male_first
    for _ in range(60):
        name = f"{rng.choice(pool)} {rng.choice(bank.middle)} {rng.choice(bank.last)}"
        if name.casefold() not in used and name.casefold() not in BLOCKED_NAMES:
            used.add(name.casefold())
            return name
    # Extremely unlikely fallback: add a second middle name.
    for _ in range(60):
        name = (
            f"{rng.choice(pool)} {rng.choice(bank.middle)} "
            f"{rng.choice(bank.middle)} {rng.choice(bank.last)}"
        )
        if name.casefold() not in used and name.casefold() not in BLOCKED_NAMES:
            used.add(name.casefold())
            return name
    raise RosterError("Could not generate a unique member name")


def _build_roster_cached(seed: int) -> tuple[Member, ...]:
    factions = load_factions()
    provinces = load_provinces()
    bank = load_name_bank()

    if len(factions) != 8:
        raise RosterError(f"Expected 8 factions, got {len(factions)}")
    if sum(faction.seats for faction in factions) != 580:
        raise RosterError("Faction seats must sum to 580")
    if len(provinces) != 38:
        raise RosterError(f"Expected 38 provinces, got {len(provinces)}")
    if sum(province.seats for province in provinces) != 580:
        raise RosterError("Province seats must sum to 580")

    faction_slots = [faction for faction in factions for _ in range(faction.seats)]
    province_slots = [province for province in provinces for _ in range(province.seats)]
    random.Random(seed).shuffle(province_slots)

    rows: list[dict] = []
    for member_id, (faction, province) in enumerate(zip(faction_slots, province_slots), start=1):
        rows.append(
            {
                "id": member_id,
                "faction": faction.id,
                "coalition": faction.coalition,
                "province": province.name,
                "commission": "",
                "dapil": "",
                "role": "Anggota",
            }
        )

    commission_slots = _commission_slots(factions)
    by_faction: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_faction[row["faction"]].append(row)
    for faction in factions:
        for row, commission_id in zip(by_faction[faction.id], commission_slots[faction.id]):
            row["commission"] = commission_id

    by_province: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_province[row["province"]].append(row)
    for province_index, province in enumerate(provinces):
        group = by_province[province.name]
        random.Random(seed + 200 + province_index).shuffle(group)
        cursor = 0
        for dapil in _dapil_plan(province):
            for row in group[cursor : cursor + dapil.seats]:
                row["dapil"] = dapil.name
            cursor += dapil.seats
        if cursor != len(group):
            raise RosterError(f"Dapil allocation mismatch for {province.name}")

    _assign_roles(rows)

    used_names: set[str] = set()
    members: list[Member] = []
    for row in rows:
        rng = random.Random(seed + 1000 + row["id"])
        gender = "P" if row["id"] % 5 == 0 else "L"
        commission = commission_by_id(row["commission"])
        expertise_pool = list(dict.fromkeys(commission.categories + commission.scope))
        primary_expertise = rng.choice(commission.categories or commission.scope)
        secondary_pool = [item for item in expertise_pool if item != primary_expertise]
        rng.shuffle(secondary_pool)
        expertise = [primary_expertise, *secondary_pool[:2]]
        if len(expertise) < 2:
            expertise.append("Kebijakan Publik")

        members.append(
            Member(
                id=row["id"],
                name=_unique_name(rng, bank, gender, used_names),
                gender=gender,
                age=rng.randint(32, 68),
                faction=row["faction"],
                coalition=row["coalition"],
                commission=row["commission"],
                role=row["role"],
                dapil=row["dapil"],
                province=row["province"],
                education=rng.choice(EDUCATION),
                prior_career=rng.choice(CAREERS),
                expertise=expertise,
                communication_style=rng.choice(STYLES),
                signature_issue=rng.choice(commission.scope),
            )
        )

    result = tuple(members)
    validate_roster(result)
    return result


def build_roster(seed: int = DEFAULT_SEED) -> list[Member]:
    """Return a fresh list of the deterministic 580-member roster."""
    return list(_build_roster_cached(seed))


@lru_cache(maxsize=1)
def roster_index() -> dict[int, Member]:
    return {member.id: member for member in _build_roster_cached(DEFAULT_SEED)}


def get_member(member_id: int) -> Member:
    try:
        return roster_index()[member_id]
    except KeyError as exc:
        raise KeyError(f"Unknown member id: {member_id}") from exc


def faction_seat_counts(members: list[Member] | tuple[Member, ...]) -> dict[str, int]:
    return dict(Counter(member.faction for member in members))


def commission_member_counts(members: list[Member] | tuple[Member, ...]) -> dict[str, int]:
    return dict(Counter(member.commission for member in members))


def dapil_member_counts(members: list[Member] | tuple[Member, ...]) -> dict[str, int]:
    return dict(Counter(member.dapil for member in members))


def roster_stats(members: list[Member] | tuple[Member, ...]) -> dict[str, int]:
    return {
        "members": len(members),
        "factions": len({member.faction for member in members}),
        "commissions": len({member.commission for member in members}),
        "provinces": len({member.province for member in members}),
        "dapils": len({member.dapil for member in members}),
        "women": sum(1 for member in members if member.gender == "P"),
        "government": sum(1 for member in members if member.coalition == "Pemerintah"),
        "opposition": sum(1 for member in members if member.coalition == "Oposisi"),
    }


def validate_roster(members: tuple[Member, ...] | list[Member]) -> None:
    if len(members) != 580:
        raise RosterError(f"Expected 580 members, got {len(members)}")
    if len({member.id for member in members}) != 580:
        raise RosterError("Member IDs must be unique")
    if len({member.name for member in members}) != 580:
        raise RosterError("Member names must be unique")

    expected_factions = {faction.id: faction.seats for faction in load_factions()}
    if faction_seat_counts(members) != expected_factions:
        raise RosterError("Faction seat totals do not match the 2024 composition")

    commission_counts = commission_member_counts(members)
    if len(commission_counts) != 13:
        raise RosterError(f"Expected 13 commissions, got {len(commission_counts)}")
    if not all(40 <= count <= 50 for count in commission_counts.values()):
        raise RosterError("Commission sizes must stay between 40 and 50")

    by_commission: dict[str, set[str]] = defaultdict(set)
    for member in members:
        by_commission[member.commission].add(member.faction)
    if not all(len(factions) == 8 for factions in by_commission.values()):
        raise RosterError("Every commission must contain every faction")

    if sum(1 for member in members if member.gender == "P") < 100:
        raise RosterError("Roster must contain at least 100 women")

    roles = Counter(member.role for member in members)
    if roles["Ketua"] != 13 or roles["Wakil Ketua"] != 26 or roles["Sekretaris"] != 13:
        raise RosterError(f"Unexpected leadership distribution: {dict(roles)}")

    by_province = Counter(member.province for member in members)
    province_seats = {province.name: province.seats for province in load_provinces()}
    if by_province != province_seats:
        raise RosterError("Province member counts do not match province seat totals")

    dapil_counts = Counter(member.dapil for member in members)
    dapil_seats = {
        dapil.name: dapil.seats
        for province in load_provinces()
        for dapil in _dapil_plan(province)
    }
    if dapil_counts != dapil_seats:
        raise RosterError("Dapil member counts do not match dapil seat totals")
