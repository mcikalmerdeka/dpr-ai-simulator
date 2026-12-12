"""Streamlit-cached accessors for roster, reference data, and models."""

from __future__ import annotations

import streamlit as st

from .commissions import load_commissions
from .domain import Commission, Faction, Member
from .models import build_language_model
from .roster import build_roster, load_factions


@st.cache_resource
def get_roster() -> list[Member]:
    return build_roster()


@st.cache_resource
def get_factions() -> list[Faction]:
    return list(load_factions())


@st.cache_resource
def get_commissions() -> list[Commission]:
    return list(load_commissions())


@st.cache_resource
def get_llm(effort: str):
    return build_language_model(effort)


def get_member(member_id: int) -> Member | None:
    return next((member for member in get_roster() if member.id == member_id), None)
