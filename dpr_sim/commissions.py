"""Commission data loading and category routing."""

from __future__ import annotations

import json
from functools import lru_cache

from .config import DATA_DIR
from .domain import Commission


class CommissionDataError(ValueError):
    """Raised when the commission data file is missing or malformed."""


@lru_cache(maxsize=1)
def _load_document() -> dict:
    path = DATA_DIR / "commissions.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CommissionDataError(f"Commission data not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CommissionDataError(f"Commission data is not valid JSON: {path}") from exc

    entries = payload.get("commissions")
    routes = payload.get("category_routes")
    if not isinstance(entries, list) or not entries:
        raise CommissionDataError("Commission data must contain a non-empty 'commissions' list")
    if not isinstance(routes, dict) or not routes:
        raise CommissionDataError("Commission data must contain a non-empty 'category_routes' map")

    ids = {str(entry.get("id", "")).strip() for entry in entries}
    if "" in ids or len(ids) != len(entries):
        raise CommissionDataError("Commission IDs must be present and unique")

    for category, route in routes.items():
        if not isinstance(route, list) or not route:
            raise CommissionDataError(f"Category '{category}' must map to at least one commission")
        missing = [commission_id for commission_id in route if commission_id not in ids]
        if missing:
            raise CommissionDataError(
                f"Category '{category}' references unknown commissions: {', '.join(missing)}"
            )

    return payload


@lru_cache(maxsize=1)
def load_commissions() -> tuple[Commission, ...]:
    """Return the 13 commissions in file order."""
    return tuple(Commission(**entry) for entry in _load_document()["commissions"])


@lru_cache(maxsize=1)
def _commission_map() -> dict[str, Commission]:
    return {commission.id: commission for commission in load_commissions()}


@lru_cache(maxsize=1)
def _route_map() -> dict[str, tuple[str, ...]]:
    return {
        str(category): tuple(str(commission_id) for commission_id in route)
        for category, route in _load_document()["category_routes"].items()
    }


CATEGORY_OPTIONS: tuple[str, ...] = tuple(sorted(_route_map()))


def load_category_routes() -> dict[str, list[str]]:
    """Return a mutable copy of the category-to-commission routes."""
    return {category: list(route) for category, route in _route_map().items()}


def commission_by_id(commission_id: str) -> Commission:
    """Look up one commission by ID."""
    try:
        return _commission_map()[commission_id]
    except KeyError as exc:
        raise CommissionDataError(f"Unknown commission: {commission_id}") from exc


def route_category(category: str) -> list[str]:
    """Return the commissions responsible for a category."""
    normalized = str(category).strip()
    try:
        return list(_route_map()[normalized])
    except KeyError:
        known = ", ".join(CATEGORY_OPTIONS)
        raise ValueError(f"Kategori '{category}' tidak dikenal. Pilih salah satu: {known}.") from None


def primary_commission(category: str) -> str:
    """Return the first responsible commission for a category."""
    return route_category(category)[0]


def secondary_commission(category: str) -> str | None:
    """Return the second responsible commission, when the issue spans domains."""
    route = route_category(category)
    return route[1] if len(route) > 1 else None
