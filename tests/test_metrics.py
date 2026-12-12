"""Metrics and cost estimation tests."""

from __future__ import annotations

from dpr_sim.domain import CallUsage
from dpr_sim.metrics import (
    estimate_cost,
    format_duration,
    human_baseline_summary,
    merge_usage,
)


def test_merge_usage():
    first = CallUsage(
        calls=1, prompt_tokens=10, completion_tokens=5, total_tokens=15, duration_ms=100
    )
    second = CallUsage(
        calls=2, prompt_tokens=20, completion_tokens=10, total_tokens=30, duration_ms=200
    )
    assert merge_usage(first, second).model_dump() == {
        "calls": 3,
        "prompt_tokens": 30,
        "completion_tokens": 15,
        "total_tokens": 45,
        "duration_ms": 300,
    }


def test_cost_disabled_without_rates():
    usage = CallUsage(prompt_tokens=1_000_000, completion_tokens=1_000_000)
    assert estimate_cost(usage, None, None) is None


def test_cost_with_rates():
    usage = CallUsage(prompt_tokens=1_000_000, completion_tokens=1_000_000)
    assert estimate_cost(usage, 1.0, 2.0) == 3.0


def test_format_duration():
    assert format_duration(999) == "999 ms"
    assert format_duration(1500) == "1.5 s"
    assert format_duration(65_000) == "1m 5s"


def test_human_baseline():
    result = human_baseline_summary(120_000, 3.0, 12, 5)
    assert result["ai_minutes"] == 2.0
    assert result["human_prep_hours"] == 60.0
    assert result["human_total_hours"] == 63.0
