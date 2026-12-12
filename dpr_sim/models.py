"""GPT-6 Luna construction and reasoning-effort policy."""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from .config import get_api_key

MODEL_ID = "gpt-6-luna"
MODEL_LABEL = "GPT-6 Luna"
EFFORT_LEVELS = ("None", "Low", "Medium", "High")
DEFAULT_EFFORT = "Medium"
LLM_MAX_COMPLETION_TOKENS = 8192

_ADMINISTRATIVE_STAGES = frozenset({"compile", "verify"})


class MissingAPIKeyError(Exception):
    """Raised when the OpenAI API key is not configured."""


def build_language_model(effort: str) -> BaseChatModel:
    """Build GPT-6 Luna with the chosen reasoning effort."""
    if effort not in EFFORT_LEVELS:
        raise ValueError(
            f"Unsupported effort '{effort}'. Choose one of: {', '.join(EFFORT_LEVELS)}."
        )

    api_key = get_api_key()
    if not api_key:
        raise MissingAPIKeyError(
            "OPENAI_API_KEY is not configured. Add it to your .env file or "
            "Streamlit secrets, then restart the app."
        )

    return ChatOpenAI(
        model=MODEL_ID,
        api_key=api_key,
        max_completion_tokens=LLM_MAX_COMPLETION_TOKENS,
        reasoning_effort=effort.lower(),
        timeout=120,
        max_retries=0,
    )


def effort_for_stage(stage: str, user_effort: str) -> str:
    """Administrative stages run cheaply; substantive stages use the user's effort."""
    if stage in _ADMINISTRATIVE_STAGES:
        return "None" if user_effort == "None" else "Low"
    return user_effort
