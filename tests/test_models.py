"""Model construction and effort policy tests."""

from __future__ import annotations

import pytest

from dpr_sim.models import (
    DEFAULT_EFFORT,
    EFFORT_LEVELS,
    MODEL_ID,
    MissingAPIKeyError,
    build_language_model,
    effort_for_stage,
)


def test_model_constants():
    assert MODEL_ID == "gpt-6-luna"
    assert EFFORT_LEVELS == ("None", "Low", "Medium", "High")
    assert DEFAULT_EFFORT == "Medium"


def test_build_language_model_rejects_unknown_effort(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    with pytest.raises(ValueError):
        build_language_model("Extreme")


def test_build_language_model_requires_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(MissingAPIKeyError, match="OPENAI_API_KEY"):
        build_language_model("Low")


def test_effort_for_stage_lowers_administrative_stages():
    assert effort_for_stage("compile", "High") == "Low"
    assert effort_for_stage("verify", "High") == "Low"
    assert effort_for_stage("debate", "High") == "High"
    assert effort_for_stage("compile", "None") == "None"
