"""Token, duration, and illustrative human-baseline metrics."""

from __future__ import annotations

from .domain import CallUsage, SessionMetrics


def merge_usage(first: CallUsage, second: CallUsage) -> CallUsage:
    return first.merged(second)


def estimate_cost(
    usage: CallUsage,
    input_rate_per_1m: float | None,
    output_rate_per_1m: float | None,
) -> float | None:
    """Estimate USD cost when both per-1M-token rates are configured."""
    if input_rate_per_1m is None or output_rate_per_1m is None:
        return None
    return round(
        (usage.prompt_tokens / 1_000_000) * input_rate_per_1m
        + (usage.completion_tokens / 1_000_000) * output_rate_per_1m,
        6,
    )


def session_cost(
    metrics: SessionMetrics,
    input_rate_per_1m: float | None,
    output_rate_per_1m: float | None,
) -> float | None:
    usage = CallUsage(
        prompt_tokens=metrics.prompt_tokens,
        completion_tokens=metrics.completion_tokens,
    )
    return estimate_cost(usage, input_rate_per_1m, output_rate_per_1m)


def format_duration(ms: int) -> str:
    """Compact duration for UI display."""
    if ms < 1000:
        return f"{ms} ms"
    if ms < 60_000:
        return f"{ms / 1000:.1f} s"
    minutes = ms // 60_000
    seconds = (ms % 60_000) // 1000
    return f"{minutes}m {seconds}s"


def human_baseline_summary(
    ai_duration_ms: int,
    hearing_hours: float,
    staff: int,
    days: int,
) -> dict[str, float]:
    """Illustrative human process; assumptions are explicit and editable."""
    ai_minutes = round(ai_duration_ms / 60_000, 1)
    prep_hours = round(float(staff) * float(days), 1)
    total_hours = round(float(hearing_hours) + prep_hours, 1)
    return {
        "ai_minutes": ai_minutes,
        "human_hearing_hours": round(float(hearing_hours), 1),
        "human_staff": float(staff),
        "human_days": float(days),
        "human_prep_hours": prep_hours,
        "human_total_hours": total_hours,
    }
