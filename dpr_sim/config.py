"""Application paths, constants, and secret lookup."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger(__name__)

DATA_DIR = PROJECT_ROOT / "data"

APP_TITLE = "Ruang Sidang AI"
APP_TAGLINE = "580 kursi. 9 pikiran yang bangun."

DEFAULT_PARTICIPANTS = 9
MIN_PARTICIPANTS = 6
MAX_PARTICIPANTS = 12
DEFAULT_ROUNDS = 2
MAX_DEBATERS = 6
MAX_AGENDA_CHARS = 6000

DEFAULT_HUMAN_HEARING_HOURS = 3.0
DEFAULT_HUMAN_STAFF = 12
DEFAULT_HUMAN_DAYS = 5

# OpenAI GPT-6 Luna standard pricing, USD per 1M tokens (verified 2026-12-12).
# Source: https://developers.openai.com/api/docs/models/gpt-6-luna
# Standard rate applies below 272K input tokens; above that, input doubles and
# output is 1.5x for the whole request. Env vars override these defaults.
GPT6_LUNA_INPUT_PRICE_PER_1M = 0.10
GPT6_LUNA_OUTPUT_PRICE_PER_1M = 0.50

SYNTHETIC_DISCLAIMER = (
    "Semua nama, persona, dan dinamika partai dalam simulasi ini fiktif. "
    "Aplikasi ini bukan DPR RI dan tidak menghasilkan keputusan yang mengikat."
)
SESSION_ONLY_NOTE = "Sesi disimpan di browser dan hilang saat refresh. Unduh dossier untuk menyimpannya."


def get_secret(name: str) -> str | None:
    """Read a secret from the environment, then Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value

    try:
        import streamlit as st

        secret = st.secrets[name]
        return str(secret) if secret else None
    except Exception:  # noqa: BLE001 - secrets are optional outside the app
        return None


def get_api_key() -> str | None:
    """Return the OpenAI API key without caching it at import time."""
    return get_secret("OPENAI_API_KEY")


def _parse_rate(name: str) -> float | None:
    raw = get_secret(name)
    if raw is None or str(raw).strip() == "":
        return None
    try:
        value = float(raw)
    except ValueError:
        logger.warning("Ignoring invalid %s value", name)
        return None
    if value < 0:
        logger.warning("Ignoring negative %s value", name)
        return None
    return value


def get_cost_rates() -> tuple[float | None, float | None]:
    """Return USD-per-1M-token rates, with GPT-6 Luna standard defaults.

    Environment or Streamlit-secret overrides win; invalid values fall back to
    the verified standard rates instead of hiding the estimate.
    """
    input_rate = _parse_rate("OPENAI_PRICE_INPUT_PER_1M")
    output_rate = _parse_rate("OPENAI_PRICE_OUTPUT_PER_1M")
    return (
        GPT6_LUNA_INPUT_PRICE_PER_1M if input_rate is None else input_rate,
        GPT6_LUNA_OUTPUT_PRICE_PER_1M if output_rate is None else output_rate,
    )
