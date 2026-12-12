"""Commission data loading and routing tests."""

from __future__ import annotations

import pytest

from dpr_sim.commissions import (
    CATEGORY_OPTIONS,
    commission_by_id,
    primary_commission,
    route_category,
    secondary_commission,
)


def test_all_categories_route():
    assert len(CATEGORY_OPTIONS) == 16
    assert primary_commission("Pendidikan") == "Komisi X"
    assert route_category("Teknologi") == ["Komisi X", "Komisi I"]
    assert secondary_commission("Teknologi") == "Komisi I"
    assert secondary_commission("Pendidikan") is None


def test_unknown_category_raises():
    with pytest.raises(ValueError, match="Kategori"):
        route_category("Astrologi")


def test_commission_lookup():
    commission = commission_by_id("Komisi V")
    assert commission.scope
    assert commission.partners
