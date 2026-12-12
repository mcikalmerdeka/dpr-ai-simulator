"""Validation of the curated data files."""

from __future__ import annotations

import json

from dpr_sim.config import DATA_DIR


def load(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def test_factions_exact():
    factions = load("factions.json")
    assert len(factions) == 8
    assert sum(f["seats"] for f in factions) == 580
    assert {f["id"] for f in factions} == {
        "PDI-P",
        "Golkar",
        "Gerindra",
        "NasDem",
        "PKB",
        "PKS",
        "PAN",
        "Demokrat",
    }
    gov = sum(f["seats"] for f in factions if f["coalition"] == "Pemerintah")
    opp = sum(f["seats"] for f in factions if f["coalition"] == "Oposisi")
    assert (gov, opp) == (417, 163)


def test_commissions_exact():
    doc = load("commissions.json")
    ids = {c["id"] for c in doc["commissions"]}
    assert len(doc["commissions"]) == 13
    assert len(ids) == 13
    assert len(doc["category_routes"]) == 16
    for route in doc["category_routes"].values():
        assert route
        assert all(commission in ids for commission in route)
    for commission in doc["commissions"]:
        assert commission["scope"]


def test_provinces_sum_to_580():
    provinces = load("provinces.json")
    assert len(provinces) == 38
    assert sum(p["seats"] for p in provinces) == 580
    assert sum(p["dapil_count"] for p in provinces) == 84
    assert all(p["seats"] > 0 and p["dapil_count"] > 0 for p in provinces)
    for province in provinces:
        assert len(province["dapils"]) == province["dapil_count"]
        assert sum(d["seats"] for d in province["dapils"]) == province["seats"]


def test_examples_and_names():
    examples = load("examples.json")
    assert len(examples) == 7
    assert all(e["content"] and e["category"] and e["province"] for e in examples)
    categories = {e["category"] for e in examples}
    routes = load("commissions.json")["category_routes"]
    assert categories <= set(routes)
    provinces = {p["name"] for p in load("provinces.json")}
    assert {e["province"] for e in examples} <= provinces
    names = load("name_bank.json")
    assert len(names["male_first"]) >= 60
    assert len(names["female_first"]) >= 60
    assert len(names["middle"]) >= 70
    assert len(names["last"]) >= 70
