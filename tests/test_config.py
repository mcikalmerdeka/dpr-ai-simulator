"""Configuration and pricing-default tests."""

from __future__ import annotations

from dpr_sim.config import get_cost_rates


def test_default_cost_rates_are_gpt6_luna_standard(monkeypatch):
    monkeypatch.delenv("OPENAI_PRICE_INPUT_PER_1M", raising=False)
    monkeypatch.delenv("OPENAI_PRICE_OUTPUT_PER_1M", raising=False)
    assert get_cost_rates() == (0.10, 0.50)


def test_cost_rate_env_overrides(monkeypatch):
    monkeypatch.setenv("OPENAI_PRICE_INPUT_PER_1M", "1.25")
    monkeypatch.setenv("OPENAI_PRICE_OUTPUT_PER_1M", "2.50")
    assert get_cost_rates() == (1.25, 2.50)


def test_invalid_cost_rate_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("OPENAI_PRICE_INPUT_PER_1M", "not-a-number")
    monkeypatch.delenv("OPENAI_PRICE_OUTPUT_PER_1M", raising=False)
    assert get_cost_rates() == (0.10, 0.50)
